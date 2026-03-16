"""FastAPI 服务入口。"""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from time import time
from typing import Any, Callable

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from backend import config
from backend.comparator import StrategyComparator
from backend.data.fetcher import default_data_service
from backend.data.syncer import default_sync_service
from backend.job_manager import backtest_job_store, data_sync_job_store, start_daemon_thread
from backend.llm.analyzer import LlmAnalyzer
from backend.logging_utils import setup_logger
from backend.models import (
    BacktestJobRequest,
    BacktestJobStatus,
    BacktestResponse,
    DataSyncJobRequest,
    DataSyncJobStatus,
    PeriodInfo,
    SummaryInfo,
)


LOGGER = setup_logger("backend.main", "backend.log")

app = FastAPI(title=config.API_TITLE, version=config.API_VERSION)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.DEFAULT_FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

comparator = StrategyComparator()
analyzer = LlmAnalyzer()
BACKTEST_CACHE: dict[str, tuple[float, BacktestResponse]] = {}


def sanitize_json_value(value: Any) -> Any:
    """递归清理 JSON 不支持的浮点值。

    FastAPI 最终会把 Pydantic 模型转成 JSON。
    只要任意层级里混入 `nan` 或 `inf`，整个响应就会直接抛 500。
    这里统一在 API 出口前做一次递归清理，避免极端指标值污染整包结果。
    """

    if isinstance(value, float):
        return value if math.isfinite(value) else 0.0
    if isinstance(value, list):
        return [sanitize_json_value(item) for item in value]
    if isinstance(value, dict):
        return {key: sanitize_json_value(item) for key, item in value.items()}
    return value


def sanitize_backtest_response(response: BacktestResponse) -> BacktestResponse:
    """把回测响应中的非有限浮点收敛为安全值。"""

    return BacktestResponse.model_validate(sanitize_json_value(response.model_dump()))


def build_cache_key(stock: str, years: int, settlement_mode: str) -> str:
    """构造缓存键。"""

    return f"{stock}|{years}|{settlement_mode}"


def get_cached_backtest(stock: str, years: int, settlement_mode: str) -> BacktestResponse | None:
    """读取缓存结果。"""

    key = build_cache_key(stock, years, settlement_mode)
    cached = BACKTEST_CACHE.get(key)
    if not cached:
        return None
    created_at, payload = cached
    if time() - created_at > config.CACHE_TTL_SECONDS:
        BACKTEST_CACHE.pop(key, None)
        return None
    return sanitize_backtest_response(payload)


def create_backtest_response(
    stock: str,
    years: int,
    settlement_mode: str,
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> BacktestResponse:
    """执行完整回测并组装响应。"""

    cached = get_cached_backtest(stock, years, settlement_mode)
    if cached:
        return cached

    loaded = default_data_service.load_stock_data(stock, years)
    rankings = comparator.run_all(
        loaded.df,
        settlement_mode=settlement_mode,
        progress_callback=progress_callback,
    )
    best = comparator.best_strategy(rankings)
    response = BacktestResponse(
        stock_info=loaded.stock_info,
        period=PeriodInfo(
            start_date=loaded.df["trade_date"].iloc[0].strftime("%Y-%m-%d"),
            end_date=loaded.df["trade_date"].iloc[-1].strftime("%Y-%m-%d"),
            trading_days=len(loaded.df),
        ),
        summary=SummaryInfo(
            total_instances=len(rankings),
            valid_instances=sum(item.status == "ok" for item in rankings),
            skipped=sum(item.status != "ok" for item in rankings),
        ),
        best_strategy=best,
        rankings=rankings,
        price_series=default_data_service.dataframe_to_price_series(loaded.df),
        warning=loaded.warnings,
        features={"llm_enabled": analyzer.enabled, "generated_at": datetime.now().isoformat()},
    )
    if response.summary.valid_instances == 0 and response.best_strategy is not None:
        response.warning.append("全部策略均为样本不足，当前最佳策略仅供参考，不参与严格排名。")
    response = sanitize_backtest_response(response)
    BACKTEST_CACHE[build_cache_key(stock, years, settlement_mode)] = (time(), response)
    return response


def _run_backtest_job(job_id: str, stock: str, years: int, settlement_mode: str) -> None:
    """后台执行回测任务。"""

    try:
        backtest_job_store.update_running(
            job_id,
            progress=0.0,
            completed_instances=0,
            total_instances=len(comparator.strategies),
            message="正在准备行情与策略实例",
        )

        def _on_progress(completed: int, total: int, instance_name: str) -> None:
            backtest_job_store.update_running(
                job_id,
                progress=round(completed / total * 100, 2) if total else 0.0,
                completed_instances=completed,
                total_instances=total,
                message=f"正在回测策略：{instance_name}",
            )

        response = create_backtest_response(
            stock,
            years,
            settlement_mode,
            progress_callback=_on_progress,
        )
        backtest_job_store.complete(job_id, response, "回测已完成")
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("后台回测任务失败 | job_id=%s | error=%s", job_id, exc)
        backtest_job_store.fail(job_id, str(exc))


def _run_data_sync_job(job_id: str, scope: str) -> None:
    """后台执行数据同步任务。"""

    if scope != "all_market":
        data_sync_job_store.fail(job_id, f"不支持的数据同步范围：{scope}")
        return

    try:
        data_sync_job_store.update_running(
            job_id,
            progress=0.0,
            completed_stocks=0,
            total_stocks=0,
            current_stock=None,
            message="正在获取全市场股票列表",
        )

        def _on_progress(completed: int, total: int, current_stock: str | None, message: str) -> None:
            data_sync_job_store.update_running(
                job_id,
                progress=round(completed / total * 100, 2) if total else 0.0,
                completed_stocks=completed,
                total_stocks=total,
                current_stock=current_stock,
                message=message,
            )

        summary = default_sync_service.sync_all_market(progress_callback=_on_progress, mode="full")
        data_sync_job_store.complete(job_id, f"数据同步完成，失败 {summary['failed']} 只。")
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("后台数据同步任务失败 | job_id=%s | error=%s", job_id, exc)
        data_sync_job_store.fail(job_id, str(exc))


@app.get("/api/stock/search")
def search_stock(q: str = Query("", description="股票代码或名称关键字")) -> list[dict[str, object]]:
    """股票搜索接口。"""

    LOGGER.info("收到搜索请求 | q=%s", q)
    return [item.model_dump() for item in default_data_service.search_stocks(q)]


@app.get("/api/backtest", response_model=BacktestResponse)
def backtest(
    stock: str = Query(..., description="股票代码或名称"),
    years: int = Query(config.DEFAULT_YEARS, ge=1, le=10, description="回看年数"),
    settlement_mode: str = Query(config.DEFAULT_SETTLEMENT_MODE, description="T+0/T+1/T+2"),
) -> BacktestResponse:
    """批量回测接口。"""

    LOGGER.info("收到回测请求 | stock=%s | years=%s | settlement=%s", stock, years, settlement_mode)
    try:
        return create_backtest_response(stock, years, settlement_mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("回测请求失败 | stock=%s | error=%s", stock, exc)
        raise HTTPException(status_code=500, detail="回测服务执行失败。") from exc


@app.post("/api/backtest/jobs", response_model=BacktestJobStatus)
def create_backtest_job(payload: BacktestJobRequest) -> BacktestJobStatus:
    """创建回测后台任务。"""

    LOGGER.info(
        "收到回测任务创建请求 | stock=%s | years=%s | settlement=%s",
        payload.stock,
        payload.years,
        payload.settlement_mode,
    )
    try:
        cached = get_cached_backtest(payload.stock, payload.years, payload.settlement_mode)
        if cached:
            job = backtest_job_store.create(
                total_instances=len(comparator.strategies),
                message="命中缓存",
            )
            completed_job = backtest_job_store.complete(job.job_id, cached, "命中缓存")
            if completed_job:
                return completed_job

        job = backtest_job_store.create(
            total_instances=len(comparator.strategies),
            message="排队中",
        )
        start_daemon_thread(
            _run_backtest_job,
            name=f"backtest-job-{job.job_id}",
            args=(job.job_id, payload.stock, payload.years, payload.settlement_mode),
        )
        return job
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("创建回测任务失败 | error=%s", exc)
        raise HTTPException(status_code=500, detail="创建回测任务失败。") from exc


@app.get("/api/backtest/jobs/{job_id}", response_model=BacktestJobStatus)
def get_backtest_job(job_id: str) -> BacktestJobStatus:
    """查询回测任务状态。"""

    job = backtest_job_store.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="未找到回测任务。")
    return job


@app.post("/api/data-sync/jobs", response_model=DataSyncJobStatus)
def create_data_sync_job(payload: DataSyncJobRequest) -> DataSyncJobStatus:
    """创建数据同步后台任务。"""

    LOGGER.info("收到数据同步任务创建请求 | scope=%s", payload.scope)
    try:
        if not config.TUSHARE_API_KEY:
            raise HTTPException(status_code=400, detail="未检测到 TUSHARE_API_KEY，无法启动数据同步任务。")
        job = data_sync_job_store.create(message="排队中")
        start_daemon_thread(
            _run_data_sync_job,
            name=f"data-sync-job-{job.job_id}",
            args=(job.job_id, payload.scope),
        )
        return job
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("创建数据同步任务失败 | error=%s", exc)
        raise HTTPException(status_code=500, detail="创建数据同步任务失败。") from exc


@app.get("/api/data-sync/jobs/{job_id}", response_model=DataSyncJobStatus)
def get_data_sync_job(job_id: str) -> DataSyncJobStatus:
    """查询数据同步任务状态。"""

    job = data_sync_job_store.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="未找到数据同步任务。")
    return job


@app.get("/api/analysis")
def analysis(
    stock: str = Query(..., description="股票代码或名称"),
    years: int = Query(config.DEFAULT_YEARS, ge=1, le=10),
    settlement_mode: str = Query(config.DEFAULT_SETTLEMENT_MODE),
) -> StreamingResponse:
    """AI 分析 SSE 接口。"""

    LOGGER.info("收到 AI 分析请求 | stock=%s | years=%s | settlement=%s", stock, years, settlement_mode)

    def event_stream() -> object:
        try:
            response = create_backtest_response(stock, years, settlement_mode)
            yield from analyzer.stream_analysis(response)
        except ValueError as exc:
            yield f"data: {json.dumps({'type': 'error', 'content': str(exc)}, ensure_ascii=False)}\n\n"
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("AI 分析请求失败 | stock=%s | error=%s", stock, exc)
            yield f"data: {json.dumps({'type': 'error', 'content': 'AI 分析服务执行失败。'}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


if Path(config.FRONTEND_DIST_DIR).exists():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIST_DIR, html=True), name="frontend")
