"""回测器测试。"""

from __future__ import annotations

import pandas as pd

from backend.engine.backtester import Backtester


def build_sample_df() -> pd.DataFrame:
    """构造简单的测试行情。"""

    return pd.DataFrame(
        {
            "trade_date": pd.to_datetime(
                ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"]
            ),
            "adj_open": [10, 11, 12, 13, 14],
            "adj_high": [10.5, 11.5, 12.5, 13.5, 14.5],
            "adj_low": [9.5, 10.5, 11.5, 12.5, 13.5],
            "adj_close": [10.2, 11.3, 12.4, 13.1, 14.1],
            "vol": [1000, 1000, 1000, 1000, 1000],
            "is_suspended": [False, False, False, False, False],
            "is_limit_up": [False, False, False, False, False],
            "is_limit_down": [False, False, False, False, False],
        }
    )


def test_backtester_executes_next_day_and_marks_small_sample_skipped() -> None:
    """信号应在次日开盘执行，且样本太少时标记为跳过。"""

    df = build_sample_df()
    signals = pd.Series([0, 1, 0, -1, 0], index=df.index)
    result = Backtester(initial_capital=100_000).run(
        df=df,
        signals=signals,
        instance_name="Test",
        strategy_type="Unit",
        category="测试",
        description="test",
        parameters={},
        settlement_mode="T+1",
    )

    assert len(result.trades) == 2
    assert result.trades[0].date == "2024-01-03"
    assert result.trades[1].date == "2024-01-05"
    assert result.status == "skipped"

