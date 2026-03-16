"""RSI + MACD 组合策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import macd, rsi
from backend.strategies.base import BaseStrategy


class RsiMacdStrategy(BaseStrategy):
    """RSI 回暖且 MACD 金叉买入，任一转弱卖出。"""

    strategy_type = "RSI+MACD"
    category = "组合策略"
    description = "RSI 回暖且 MACD 金叉买入，任一转弱卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        rsi_window = int(self.parameters["rsi_window"])
        lower = float(self.parameters["lower"])
        upper = float(self.parameters["upper"])
        fast = int(self.parameters["fast"])
        slow = int(self.parameters["slow"])
        signal_window = int(self.parameters["signal"])
        rsi_value = rsi(df["adj_close"], rsi_window)
        dif, dea, _ = macd(df["adj_close"], fast, slow, signal_window)
        buy = self.crossover(rsi_value, pd.Series(lower, index=df.index)) & self.crossover(dif, dea)
        sell = self.crossunder(rsi_value, pd.Series(upper, index=df.index)) | self.crossunder(dif, dea)
        return self.signals_from_conditions(buy, sell)

