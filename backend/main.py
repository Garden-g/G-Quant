"""FastAPI 服务入口。"""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from time import time
from typing import Callable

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
    BacktestFeatureInfo,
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


def _sanitize_finite_float(value: float, *, field_name: str) -> float:
    """把衍生指标中的非有限值收敛为 0.0。

    这里只允许清洗“衍生统计值”，例如综合评分或最佳策略摘要。
    原始价格、K 线、净值曲线等关键业务字段如果出现非有限值，
    说明数据链路本身有 bug，应该被显式拦截，而不是静默改成 0。
    """

    if math.isfinite(value):
        return float(value)
    LOGGER.warning("检测到非有限衍生值，已回退为 0.0 | field=%s | value=%s", field_name, value)
    return 0.0


def sanitize_backtest_response_metrics(response: BacktestResponse) -> BacktestResponse:
    """只清洗指标类字段，避免极端统计值把 JSON 序列化打崩。

    这一步故意不碰价格序列、净值曲线和交易价格。
    因为这些字段一旦出错，继续返回 0 只会制造“伪成功”。
    """

    sanitized = response.model_copy(deep=True)

    if sanitized.best_strategy is not None:
        sanitized.best_strategy.composite_score = _sanitize_finite_float(
            sanitized.best_strategy.composite_score,
            field_name="best_strategy.composite_score",
        )
        sanitized.best_strategy.annual_return = _sanitize_finite_float(
            sanitized.best_strategy.annual_return,
            field_name="best_strategy.annual_return",
        )
        sanitized.best_strategy.sharpe_ratio = _sanitize_finite_float(
            sanitized.best_strategy.sharpe_ratio,
            field_name="best_strategy.sharpe_ratio",
        )
        sanitized.best_strategy.max_drawdown = _sanitize_finite_float(
            sanitized.best_strategy.max_drawdown,
            field_name="best_strategy.max_drawdown",
        )

    for index, ranking in enumerate(sanitized.rankings):
        ranking.composite_score = _sanitize_finite_float(
            ranking.composite_score,
            field_name=f"rankings[{index}].composite_score",
        )
        ranking.metrics.annual_return = _sanitize_finite_float(
            ranking.metrics.annual_return,
            field_name=f"rankings[{index}].metrics.annual_return",
        )
        ranking.metrics.total_return = _sanitize_finite_float(
            ranking.metrics.total_return,
            field_name=f"rankings[{index}].metrics.total_return",
        )
        ranking.metrics.sharpe_ratio = _sanitize_finite_float(
            ranking.metrics.sharpe_ratio,
            field_name=f"rankings[{index}].metrics.sharpe_ratio",
        )
        ranking.metrics.max_drawdown = _sanitize_finite_float(
            ranking.metrics.max_drawdown,
            field_name=f"rankings[{index}].metrics.max_drawdown",
        )
        ranking.metrics.win_rate = _sanitize_finite_float(
            ranking.metrics.win_rate,
            field_name=f"rankings[{index}].metrics.win_rate",
        )
        ranking.metrics.profit_loss_ratio = _sanitize_finite_float(
            ranking.metrics.profit_loss_ratio,
            field_name=f"rankings[{index}].metrics.profit_loss_ratio",
        )
        ranking.metrics.sortino_ratio = _sanitize_finite_float(
            ranking.metrics.sortino_ratio,
            field_name=f"rankings[{index}].metrics.sortino_ratio",
        )
        ranking.metrics.calmar_ratio = _sanitize_finite_float(
            ranking.metrics.calmar_ratio,
            field_name=f"rankings[{index}].metrics.calmar_ratio",
        )

    return sanitized


def validate_backtest_response_payload(response: BacktestResponse) -> None:
    """校验关键价格/净值字段必须为有限值。

    这里不做静默修复，而是直接阻断响应。
    原因是价格、净值和成交价属于核心业务数据，出现 NaN/Inf
    说明数据合并或回测流程有真实缺陷，必须暴露出来修。
    """

    for index, bar in enumerate(response.price_series):
        for field_name in ("open", "high", "low", "close", "volume"):
            value = getattr(bar, field_name)
            if not math.isfinite(value):
                LOGGER.error(
                    "回测响应存在非法行情值 | section=price_series | index=%s | field=%s | value=%s",
                    index,
                    field_name,
                    value,
                )
                raise ValueError(f"回测价格数据异常：price_series[{index}].{field_name}")

    for ranking_index, ranking in enumerate(response.rankings):
        for point_index, point in enumerate(ranking.equity_curve):
            if not math.isfinite(point.value):
                LOGGER.error(
                    "回测响应存在非法净值曲线值 | ranking=%s | point=%s | value=%s",
                    ranking.instance_name,
                    point_index,
                    point.value,
                )
                raise ValueError(
                    f"回测净值数据异常：rankings[{ranking_index}].equity_curve[{point_index}].value"
                )
        for point_index, point in enumerate(ranking.drawdown_curve):
            if not math.isfinite(point.value):
                LOGGER.error(
                    "回测响应存在非法回撤曲线值 | ranking=%s | point=%s | value=%s",
                    ranking.instance_name,
                    point_index,
                    point.value,
                )
                raise ValueError(
                    f"回测回撤数据异常：rankings[{ranking_index}].drawdown_curve[{point_index}].value"
                )
        for trade_index, trade in enumerate(ranking.trades):
            if not math.isfinite(trade.price):
                LOGGER.error(
                    "回测响应存在非法成交价 | ranking=%s | trade=%s | value=%s",
                    ranking.instance_name,
                    trade_index,
                    trade.price,
                )
                raise ValueError(
                    f"回测成交数据异常：rankings[{ranking_index}].trades[{trade_index}].price"
                )
            if trade.return_rate is not None and not math.isfinite(trade.return_rate):
                LOGGER.error(
                    "回测响应存在非法收益率 | ranking=%s | trade=%s | value=%s",
                    ranking.instance_name,
                    trade_index,
                    trade.return_rate,
                )
                raise ValueError(
                    f"回测成交数据异常：rankings[{ranking_index}].trades[{trade_index}].return_rate"
                )


def build_cache_key(stock: str, years: int, settlement_mode: str) -> str:
    """构造缓存键。"""

    return f"{config.RESEARCH_POSITION_MODE}|{stock}|{years}|{settlement_mode}"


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
    try:
        sanitized = sanitize_backtest_response_metrics(payload)
        validate_backtest_response_payload(sanitized)
        return sanitized
    except ValueError as exc:
        LOGGER.warning("检测到无效缓存回测结果，已丢弃缓存 | key=%s | error=%s", key, exc)
        BACKTEST_CACHE.pop(key, None)
        return None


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
        features=BacktestFeatureInfo(
            llm_enabled=analyzer.enabled,
            generated_at=datetime.now().isoformat(),
            mode=config.RESEARCH_POSITION_MODE,
            lot_size=config.RESEARCH_POSITION_LOT_SIZE,
            equity_basis=config.INITIAL_CAPITAL,
            capital_constrained=config.RESEARCH_CAPITAL_CONSTRAINED,
        ),
    )
    if response.summary.valid_instances == 0 and response.best_strategy is not None:
        response.warning.append("全部策略均为样本不足，当前最佳策略仅供参考，不参与严格排名。")
    response = sanitize_backtest_response_metrics(response)
    validate_backtest_response_payload(response)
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
