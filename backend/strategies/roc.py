"""ROC 动量策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import roc
from backend.strategies.base import BaseStrategy


class RocStrategy(BaseStrategy):
    """ROC 上穿正阈值买入，下穿负阈值卖出。"""

    strategy_type = "ROC"
    category = "动量反转"
    description = "ROC 上穿正阈值买入，下穿负阈值卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        buy_threshold = float(self.parameters["buy_threshold"])
        sell_threshold = float(self.parameters["sell_threshold"])
        indicator = roc(df["adj_close"], window)
        buy = self.crossover(indicator, pd.Series(buy_threshold, index=df.index))
        sell = self.crossunder(indicator, pd.Series(sell_threshold, index=df.index))
        return self.signals_from_conditions(buy, sell)
