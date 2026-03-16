"""网格交易策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import sma
from backend.strategies.base import BaseStrategy


class GridStrategy(BaseStrategy):
    """围绕均线做离散网格交易。"""

    strategy_type = "Grid"
    category = "经典系统"
    description = "价格偏离均线过深买入，回到上方网格卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        grid_pct = float(self.parameters["grid_pct"])
        levels = int(self.parameters["levels"])
        anchor = sma(df["adj_close"], window)
        lower_band = anchor * (1 - grid_pct * levels)
        upper_band = anchor * (1 + grid_pct)
        buy = self.crossover(df["adj_close"], lower_band)
        sell = self.crossunder(df["adj_close"], upper_band)
        return self.signals_from_conditions(buy, sell)
