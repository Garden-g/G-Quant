"""比较器测试。"""

from __future__ import annotations

import pandas as pd

from backend.comparator import StrategyComparator
from backend.strategies.base import BaseStrategy


class BuyAndHoldStrategy(BaseStrategy):
    """始终尝试买入的测试策略。"""

    strategy_type = "Hold"
    category = "测试"
    description = "buy once"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        return pd.Series([1] + [0] * (len(df) - 1), index=df.index)


class BrokenStrategy(BaseStrategy):
    """始终报错的测试策略。"""

    strategy_type = "Broken"
    category = "测试"
    description = "broken"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        raise RuntimeError("boom")


def build_df() -> pd.DataFrame:
    """生成比较器测试行情。"""

    return pd.DataFrame(
        {
            "trade_date": pd.to_datetime(
                ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08"]
            ),
            "adj_open": [10, 10.2, 10.4, 10.6, 10.8, 11],
            "adj_high": [10.3, 10.5, 10.6, 10.8, 11, 11.2],
            "adj_low": [9.8, 10.0, 10.2, 10.4, 10.6, 10.8],
            "adj_close": [10.1, 10.3, 10.5, 10.7, 10.9, 11.1],
            "vol": [1000, 1000, 1000, 1000, 1000, 1000],
            "is_suspended": [False] * 6,
            "is_limit_up": [False] * 6,
            "is_limit_down": [False] * 6,
        }
    )


def test_comparator_isolates_failures() -> None:
    """单个策略失败不应影响整个比较器。"""

    comparator = StrategyComparator(max_workers=2)
    comparator.strategies = [
        BuyAndHoldStrategy("Hold", {}),
        BrokenStrategy("Broken", {}),
    ]
    results = comparator.run_all(build_df(), settlement_mode="T+1")

    assert len(results) == 2
    assert any(item.instance_name == "Broken" and item.status == "failed" for item in results)


def test_comparator_reports_progress() -> None:
    """比较器应在每个策略完成后回调一次进度。"""

    comparator = StrategyComparator(max_workers=2)
    comparator.strategies = [
        BuyAndHoldStrategy("Hold-A", {}),
        BuyAndHoldStrategy("Hold-B", {}),
    ]
    progress_events: list[tuple[int, int, str]] = []

    comparator.run_all(
        build_df(),
        settlement_mode="T+1",
        progress_callback=lambda completed, total, instance_name: progress_events.append(
            (completed, total, instance_name)
        ),
    )

    assert len(progress_events) == 2
    assert progress_events[-1][0] == 2
    assert progress_events[-1][1] == 2
