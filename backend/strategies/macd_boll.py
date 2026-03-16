"""MACD + 布林带组合策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import bollinger_bands, macd
from backend.strategies.base import BaseStrategy


class MacdBollStrategy(BaseStrategy):
    """MACD 金叉且价格站回中轨上方买入，死叉或失守中轨卖出。"""

    strategy_type = "MACD+BOLL"
    category = "组合策略"
    description = "MACD 金叉配合布林带确认买入，反向卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        fast = int(self.parameters["fast"])
        slow = int(self.parameters["slow"])
        signal_window = int(self.parameters["signal"])
        boll_window = int(self.parameters["boll_window"])
        boll_std = float(self.parameters["boll_std"])
        dif, dea, _ = macd(df["adj_close"], fast, slow, signal_window)
        middle, _, _ = bollinger_bands(df["adj_close"], boll_window, boll_std)
        buy = self.crossover(dif, dea) & (df["adj_close"] > middle)
        sell = self.crossunder(dif, dea) | self.crossunder(df["adj_close"], middle)
        return self.signals_from_conditions(buy, sell)

