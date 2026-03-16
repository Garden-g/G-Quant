"""布林带策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import bollinger_bands
from backend.strategies.base import BaseStrategy


class BollingerStrategy(BaseStrategy):
    """价格回到下轨上方买入，跌回中轨下方卖出。"""

    strategy_type = "BOLL"
    category = "波动率"
    description = "价格回到下轨上方买入，跌回中轨下方卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        std_factor = float(self.parameters["std_factor"])
        middle, _, lower = bollinger_bands(df["adj_close"], window, std_factor)
        buy = self.crossover(df["adj_close"], lower)
        sell = self.crossunder(df["adj_close"], middle)
        return self.signals_from_conditions(buy, sell)

