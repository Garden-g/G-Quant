"""MACD 趋势策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import macd
from backend.strategies.base import BaseStrategy


class MacdStrategy(BaseStrategy):
    """DIF 上穿 DEA 买入，下穿卖出。"""

    strategy_type = "MACD"
    category = "趋势跟踪"
    description = "DIF 上穿 DEA 买入，下穿卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        fast = int(self.parameters["fast"])
        slow = int(self.parameters["slow"])
        signal_window = int(self.parameters["signal"])
        dif, dea, _ = macd(df["adj_close"], fast, slow, signal_window)
        buy = self.crossover(dif, dea)
        sell = self.crossunder(dif, dea)
        return self.signals_from_conditions(buy, sell)

