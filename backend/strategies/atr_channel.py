"""ATR 通道策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import atr, ema
from backend.strategies.base import BaseStrategy


class AtrChannelStrategy(BaseStrategy):
    """价格突破 ATR 上轨买入，跌破中轨卖出。"""

    strategy_type = "ATRChannel"
    category = "波动率"
    description = "价格突破 ATR 上轨买入，跌破中轨卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        ma_window = int(self.parameters["ma_window"])
        atr_window = int(self.parameters["atr_window"])
        multiplier = float(self.parameters["multiplier"])
        middle = ema(df["adj_close"], ma_window)
        upper = middle + atr(df, atr_window) * multiplier
        buy = self.crossover(df["adj_close"], upper)
        sell = self.crossunder(df["adj_close"], middle)
        return self.signals_from_conditions(buy, sell)

