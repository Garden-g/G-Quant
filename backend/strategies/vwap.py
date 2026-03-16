"""VWAP 策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import vwap
from backend.strategies.base import BaseStrategy


class VwapStrategy(BaseStrategy):
    """价格上穿滚动 VWAP 买入，下穿卖出。"""

    strategy_type = "VWAP"
    category = "量价"
    description = "价格上穿滚动 VWAP 买入，下穿卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        line = vwap(df, window)
        buy = self.crossover(df["adj_close"], line)
        sell = self.crossunder(df["adj_close"], line)
        return self.signals_from_conditions(buy, sell)

