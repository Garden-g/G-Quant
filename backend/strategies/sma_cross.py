"""SMA 双均线交叉策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import sma
from backend.strategies.base import BaseStrategy


class SmaCrossStrategy(BaseStrategy):
    """短均线上穿长均线买入，下穿卖出。"""

    strategy_type = "SMA"
    category = "趋势跟踪"
    description = "短期 SMA 上穿长期 SMA 买入，下穿卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        short_window = int(self.parameters["short_window"])
        long_window = int(self.parameters["long_window"])
        short_ma = sma(df["adj_close"], short_window)
        long_ma = sma(df["adj_close"], long_window)
        buy = self.crossover(short_ma, long_ma)
        sell = self.crossunder(short_ma, long_ma)
        return self.signals_from_conditions(buy, sell)

