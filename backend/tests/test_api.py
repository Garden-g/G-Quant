"""API 测试。"""

from __future__ import annotations

from time import time

import math
import pytest
from fastapi.testclient import TestClient

from backend.main import BACKTEST_CACHE, app, backtest_job_store, data_sync_job_store
from backend.models import BacktestResponse, Metrics, PeriodInfo, PriceBar, RankingItem, StockInfo, SummaryInfo


client = TestClient(app)


def build_backtest_response() -> BacktestResponse:
    """构造最小可用的回测响应。

    Returns:
        一个可直接放入缓存或任务结果的回测对象。
    """

    return BacktestResponse(
        stock_info=StockInfo(ts_code="600519.SH", name="贵州茅台", industry="白酒"),
        period=PeriodInfo(start_date="2023-01-01", end_date="2024-01-01", trading_days=200),
        summary=SummaryInfo(total_instances=91, valid_instances=1, skipped=0),
        rankings=[
            RankingItem(
                rank=1,
                instance_name="MACD(8,21,5)",
                strategy_type="MACD",
                category="趋势",
                description="test",
                parameters={},
                composite_score=90,
                metrics=Metrics(
                    annual_return=0.2,
                    total_return=0.3,
                    sharpe_ratio=1.1,
                    max_drawdown=-0.1,
                    win_rate=0.5,
                    profit_loss_ratio=1.4,
                    trade_count=8,
                    sortino_ratio=1.2,
                    calmar_ratio=1.5,
                ),
            )
        ],
        price_series=[
            PriceBar(date="2023-01-01", open=1, high=1, low=1, close=1, volume=1),
        ],
        warning=[],
        features={"llm_enabled": False},
    )


@pytest.fixture(autouse=True)
def reset_runtime_state() -> None:
    """清理缓存和任务仓库，避免测试互相污染。"""

    BACKTEST_CACHE.clear()
    backtest_job_store._jobs.clear()
    data_sync_job_store._jobs.clear()


def test_search_endpoint_handles_empty_query() -> None:
    """空查询应返回空数组。"""

    response = client.get("/api/stock/search", params={"q": ""})
    assert response.status_code == 200
    assert response.json() == []


def test_backtest_endpoint_requires_stock() -> None:
    """缺少 stock 参数时应返回 422。"""

    response = client.get("/api/backtest")
    assert response.status_code == 422


def test_backtest_job_returns_completed_when_cache_hit() -> None:
    """命中缓存时应直接返回已完成任务。"""

    BACKTEST_CACHE["600519|3|T+1"] = (time(), build_backtest_response())

    response = client.post(
        "/api/backtest/jobs",
        json={"stock": "600519", "years": 3, "settlement_mode": "T+1"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "completed"
    assert payload["progress"] == 100.0
    assert payload["message"] == "命中缓存"
    assert payload["result"]["stock_info"]["name"] == "贵州茅台"


def test_backtest_job_marks_failed_when_worker_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """后台回测异常时，任务状态应更新为 failed。"""

    def run_inline(target, *, name: str, args: tuple[object, ...] = ()):
        target(*args)
        return None

    def raise_error(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("backend.main.start_daemon_thread", run_inline)
    monkeypatch.setattr("backend.main.create_backtest_response", raise_error)

    response = client.post(
        "/api/backtest/jobs",
        json={"stock": "600519", "years": 3, "settlement_mode": "T+1"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "failed"
    assert payload["error"] == "boom"


def test_data_sync_job_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """未配置 Tushare Key 时应直接拒绝启动同步任务。"""

    monkeypatch.setattr("backend.main.config.TUSHARE_API_KEY", "")

    response = client.post("/api/data-sync/jobs", json={"scope": "all_market"})

    assert response.status_code == 400
    assert response.json()["detail"] == "未检测到 TUSHARE_API_KEY，无法启动数据同步任务。"


def test_backtest_job_response_sanitizes_non_finite_metrics(monkeypatch: pytest.MonkeyPatch) -> None:
    """回测任务响应里出现 nan/inf 时也不应把接口打成 500。"""

    payload = build_backtest_response()
    payload.rankings[0].metrics.sharpe_ratio = math.inf
    payload.rankings[0].metrics.sortino_ratio = math.nan
    BACKTEST_CACHE["600519|3|T+1"] = (time(), payload)

    response = client.post(
        "/api/backtest/jobs",
        json={"stock": "600519", "years": 3, "settlement_mode": "T+1"},
    )

    assert response.status_code == 200
    assert response.json()["result"]["rankings"][0]["metrics"]["sharpe_ratio"] == 0.0
