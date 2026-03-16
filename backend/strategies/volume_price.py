"""量价突破策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import sma
from backend.strategies.base import BaseStrategy


class VolumePriceStrategy(BaseStrategy):
    """放量突破前高买入，跌破均线卖出。"""

    strategy_type = "VolumePrice"
    category = "量价"
    description = "放量突破前高买入，跌破均线卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        breakout_window = int(self.parameters["breakout_window"])
        volume_window = int(self.parameters["volume_window"])
        volume_multiplier = float(self.parameters["volume_multiplier"])
        exit_window = int(self.parameters["exit_window"])
        previous_high = df["adj_high"].rolling(breakout_window, min_periods=breakout_window).max().shift(1)
        average_volume = sma(df["vol"], volume_window)
        exit_ma = sma(df["adj_close"], exit_window)
        buy = (df["adj_close"] > previous_high) & (df["vol"] > average_volume * volume_multiplier)
        sell = self.crossunder(df["adj_close"], exit_ma)
        return self.signals_from_conditions(buy, sell)

