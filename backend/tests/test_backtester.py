"""研究型回测器测试。"""

from __future__ import annotations

import pandas as pd

from backend.engine.backtester import Backtester


def build_price_frame(price: float, rows: int = 12) -> pd.DataFrame:
    """构造一组高价股样本。

    Args:
        price: 统一使用的复权开收盘价。
        rows: 生成的交易日数量。

    Returns:
        适合直接喂给回测器的最小行情 DataFrame。
    """

    trade_dates = pd.date_range("2024-01-01", periods=rows, freq="D")
    return pd.DataFrame(
        {
            "trade_date": trade_dates,
            "adj_open": [price] * rows,
            "adj_close": [price] * rows,
            "is_suspended": [False] * rows,
            "is_limit_up": [False] * rows,
            "is_limit_down": [False] * rows,
        }
    )


def test_backtester_research_mode_ignores_cash_constraint_for_high_price_stock() -> None:
    """研究模式下，高价股也应能按标准 1 手正常建仓和平仓。

    这个测试覆盖用户当前最关心的回归：
    茅台这类一手超过 10 万的股票，在策略验证口径下不能再因为本金门槛而全部失效。
    """

    df = build_price_frame(price=2000.0, rows=12)
    signals = pd.Series([1, -1, 1, -1, 1, -1, 1, -1, 1, -1, 0, 0], dtype="int64")
    backtester = Backtester(initial_capital=100000.0, research_lot_size=100)

    result = backtester.run(
        df=df,
        signals=signals,
        instance_name="Test Research",
        strategy_type="TEST",
        category="测试",
        description="验证研究型无限资金回测。",
        parameters={},
        settlement_mode="T+0",
    )

    assert result.status == "ok"
    assert result.metrics.trade_count == 5
    assert result.equity_curve[0].value == 100000.0
    assert result.trades[0].action == "buy"
    assert result.trades[0].shares == 100
    assert result.trades[1].action == "sell"
    assert result.metrics.total_return < 0


def test_backtester_research_mode_keeps_equity_basis_for_low_price_stock() -> None:
    """低价股在研究模式下也应维持统一净值基准。

    不管股票价格高低，净值起点都应该是 10 万，便于横向比较不同股票和不同策略。
    """

    df = build_price_frame(price=20.0, rows=4)
    signals = pd.Series([1, 0, -1, 0], dtype="int64")
    backtester = Backtester(initial_capital=100000.0, research_lot_size=100)

    result = backtester.run(
        df=df,
        signals=signals,
        instance_name="Low Price",
        strategy_type="TEST",
        category="测试",
        description="验证低价股研究模式。",
        parameters={},
        settlement_mode="T+1",
    )

    assert result.equity_curve[0].value == 100000.0
    assert all(point.value > 0 for point in result.equity_curve)
