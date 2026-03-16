"""API 测试。"""

from __future__ import annotations

import json
from time import time

import math
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.data.fetcher import LocalDataService
from backend.main import BACKTEST_CACHE, app, backtest_job_store, data_sync_job_store
from backend.models import (
    BacktestFeatureInfo,
    BacktestResponse,
    BestStrategySummary,
    EquityPoint,
    Metrics,
    PeriodInfo,
    PriceBar,
    RankingItem,
    StockInfo,
    SummaryInfo,
)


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
        features=BacktestFeatureInfo(
            llm_enabled=False,
            generated_at="2026-03-16T00:00:00",
        ),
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

    BACKTEST_CACHE["research|600519|3|T+1"] = (time(), build_backtest_response())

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
    BACKTEST_CACHE["research|600519|3|T+1"] = (time(), payload)

    response = client.post(
        "/api/backtest/jobs",
        json={"stock": "600519", "years": 3, "settlement_mode": "T+1"},
    )

    assert response.status_code == 200
    assert response.json()["result"]["rankings"][0]["metrics"]["sharpe_ratio"] == 0.0


def test_backtest_endpoint_returns_real_price_series_and_equity(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    """真实回测响应不应把价格和净值静默清洗成 0。

    这个测试专门防止本次回归再次出现：
    价格数据本来是正常的，却在 API 出口被错误清洗成全 0，
    导致前端看到“接口 200，但结果全是假数据”。
    """

    daily_dir = tmp_path / "daily"
    daily_dir.mkdir()
    adj_dir = tmp_path / "adj"
    adj_dir.mkdir()
    stock_basic_path = tmp_path / "stock_basic.json"

    pd.DataFrame(
        [
            {
                "ts_code": "002299.SZ",
                "trade_date": "20240101",
                "open": 10.0,
                "high": 10.6,
                "low": 9.8,
                "close": 10.3,
                "pre_close": 10.0,
                "change": 0.3,
                "pct_chg": 3.0,
                "vol": 1200,
                "amount": 6000,
            },
            {
                "ts_code": "002299.SZ",
                "trade_date": "20240102",
                "open": 10.5,
                "high": 11.0,
                "low": 10.1,
                "close": 10.8,
                "pre_close": 10.3,
                "change": 0.5,
                "pct_chg": 4.85,
                "vol": 1500,
                "amount": 7500,
            },
        ]
    ).to_csv(daily_dir / "002299.SZ.csv", index=False)
    pd.DataFrame(
        [
            {"trade_date": "20240101", "adj_factor": 2.0},
            {"trade_date": "20240102", "adj_factor": 2.2},
        ]
    ).to_csv(adj_dir / "002299.SZ.csv", index=False)
    stock_basic_path.write_text(
        json.dumps([{"ts_code": "002299.SZ", "name": "圣农发展", "industry": "农牧"}], ensure_ascii=False),
        encoding="utf-8",
    )

    service = LocalDataService(
        daily_dir=daily_dir,
        adj_dir=adj_dir,
        suspend_dir=tmp_path / "suspend",
        limit_dir=tmp_path / "limit",
        stock_basic_path=stock_basic_path,
    )

    def fake_run_all(*args, **kwargs):
        return [
            RankingItem(
                rank=1,
                instance_name="Mock Strategy",
                strategy_type="Mock",
                category="测试",
                description="用于验证价格和净值不会被错误清洗。",
                parameters={},
                composite_score=88.0,
                metrics=Metrics(
                    annual_return=0.12,
                    total_return=0.08,
                    sharpe_ratio=1.1,
                    max_drawdown=-0.05,
                    win_rate=0.6,
                    profit_loss_ratio=1.5,
                    trade_count=6,
                    sortino_ratio=1.2,
                    calmar_ratio=2.4,
                ),
                equity_curve=[
                    EquityPoint(date="2024-01-01", value=100000.0),
                    EquityPoint(date="2024-01-02", value=101200.0),
                ],
                drawdown_curve=[
                    EquityPoint(date="2024-01-01", value=0.0),
                    EquityPoint(date="2024-01-02", value=-0.01),
                ],
                trades=[],
            )
        ]

    monkeypatch.setattr("backend.main.default_data_service", service)
    monkeypatch.setattr("backend.main.comparator.run_all", fake_run_all)
    monkeypatch.setattr(
        "backend.main.comparator.best_strategy",
        lambda rankings: BestStrategySummary(
            instance_name=rankings[0].instance_name,
            strategy_type=rankings[0].strategy_type,
            category=rankings[0].category,
            composite_score=rankings[0].composite_score,
            annual_return=rankings[0].metrics.annual_return,
            sharpe_ratio=rankings[0].metrics.sharpe_ratio,
            max_drawdown=rankings[0].metrics.max_drawdown,
        ),
    )

    response = client.get("/api/backtest", params={"stock": "002299.SZ", "years": 3, "settlement_mode": "T+1"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["price_series"][0]["open"] > 0
    assert payload["price_series"][0]["close"] > 0
    assert any(item["close"] != 0 for item in payload["price_series"])
    assert payload["rankings"][0]["equity_curve"][0]["value"] == 100000.0
    assert payload["features"]["mode"] == "research"
    assert payload["features"]["lot_size"] == 100
    assert payload["features"]["equity_basis"] == 100000.0
    assert payload["features"]["capital_constrained"] is False
