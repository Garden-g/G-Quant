"""威廉指标策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import williams_r
from backend.strategies.base import BaseStrategy


class WilliamsStrategy(BaseStrategy):
    """威廉指标从超卖区回升买入，从超买区回落卖出。"""

    strategy_type = "WilliamsR"
    category = "震荡指标"
    description = "威廉指标从超卖区回升买入，从超买区回落卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        lower = float(self.parameters["lower"])
        upper = float(self.parameters["upper"])
        indicator = williams_r(df, window)
        buy = self.crossover(indicator, pd.Series(lower, index=df.index))
        sell = self.crossunder(indicator, pd.Series(upper, index=df.index))
        return self.signals_from_conditions(buy, sell)

