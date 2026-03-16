"""肯特纳通道策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import keltner_channel
from backend.strategies.base import BaseStrategy


class KeltnerStrategy(BaseStrategy):
    """价格突破上轨买入，跌破中轨卖出。"""

    strategy_type = "Keltner"
    category = "波动率"
    description = "价格突破肯特纳上轨买入，跌破中轨卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        ema_window = int(self.parameters["ema_window"])
        atr_window = int(self.parameters["atr_window"])
        atr_factor = float(self.parameters["atr_factor"])
        middle, upper, _ = keltner_channel(df, ema_window, atr_window, atr_factor)
        buy = self.crossover(df["adj_close"], upper)
        sell = self.crossunder(df["adj_close"], middle)
        return self.signals_from_conditions(buy, sell)
