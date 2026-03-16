"""BIAS 反转策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import bias
from backend.strategies.base import BaseStrategy


class BiasStrategy(BaseStrategy):
    """BIAS 偏离度低位回升买入，高位回落卖出。"""

    strategy_type = "BIAS"
    category = "动量反转"
    description = "BIAS 偏离度低位回升买入，高位回落卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        lower = float(self.parameters["lower"])
        upper = float(self.parameters["upper"])
        indicator = bias(df["adj_close"], window)
        buy = self.crossover(indicator, pd.Series(lower, index=df.index))
        sell = self.crossunder(indicator, pd.Series(upper, index=df.index))
        return self.signals_from_conditions(buy, sell)

