"""动量策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import roc, sma
from backend.strategies.base import BaseStrategy


class MomentumStrategy(BaseStrategy):
    """动量大于阈值且站上均线买入，跌回阈值下方卖出。"""

    strategy_type = "Momentum"
    category = "动量反转"
    description = "动量转强买入，动量转弱卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        threshold = float(self.parameters["threshold"])
        ma_window = int(self.parameters["ma_window"])
        momentum_value = roc(df["adj_close"], window)
        moving = sma(df["adj_close"], ma_window)
        buy = (momentum_value > threshold) & self.crossover(df["adj_close"], moving)
        sell = (momentum_value < 0) & self.crossunder(df["adj_close"], moving)
        return self.signals_from_conditions(buy, sell)

