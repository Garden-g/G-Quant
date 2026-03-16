"""海龟交易策略。"""

from __future__ import annotations

import pandas as pd

from backend.strategies.base import BaseStrategy


class TurtleStrategy(BaseStrategy):
    """突破 N 日新高买入，跌破 M 日新低卖出。"""

    strategy_type = "Turtle"
    category = "趋势跟踪"
    description = "价格突破前高买入，跌破前低卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        entry_window = int(self.parameters["entry_window"])
        exit_window = int(self.parameters["exit_window"])
        highest_high = df["adj_high"].rolling(window=entry_window, min_periods=entry_window).max().shift(1)
        lowest_low = df["adj_low"].rolling(window=exit_window, min_periods=exit_window).min().shift(1)
        buy = df["adj_close"] > highest_high
        sell = df["adj_close"] < lowest_low
        return self.signals_from_conditions(buy, sell)

