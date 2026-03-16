"""RSI 策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import rsi
from backend.strategies.base import BaseStrategy


class RsiStrategy(BaseStrategy):
    """RSI 从超卖区回升买入，从超买区回落卖出。"""

    strategy_type = "RSI"
    category = "震荡指标"
    description = "RSI 从超卖区回升买入，从超买区回落卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        lower = float(self.parameters["lower"])
        upper = float(self.parameters["upper"])
        indicator = rsi(df["adj_close"], window)
        buy = self.crossover(indicator, pd.Series(lower, index=df.index))
        sell = self.crossunder(indicator, pd.Series(upper, index=df.index))
        return self.signals_from_conditions(buy, sell)

