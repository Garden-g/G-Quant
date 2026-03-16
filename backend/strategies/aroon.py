"""Aroon 趋势策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import aroon
from backend.strategies.base import BaseStrategy


class AroonStrategy(BaseStrategy):
    """Aroon Up 高于 Down 且强势时买入，反向卖出。"""

    strategy_type = "Aroon"
    category = "趋势跟踪"
    description = "Aroon Up 高于 Aroon Down 且趋势足够强时买入，反向卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        threshold = float(self.parameters["threshold"])
        up, down = aroon(df, window)
        buy = self.crossover(up, down) & (up >= threshold)
        sell = self.crossover(down, up) & (down >= threshold)
        return self.signals_from_conditions(buy, sell)

