"""KDJ 策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import stochastic_kdj
from backend.strategies.base import BaseStrategy


class KdjStrategy(BaseStrategy):
    """K 上穿 D 且低位买入，高位死叉卖出。"""

    strategy_type = "KDJ"
    category = "震荡指标"
    description = "K 上穿 D 且低位买入，高位死叉卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        smooth = int(self.parameters["smooth"])
        lower = float(self.parameters["lower"])
        upper = float(self.parameters["upper"])
        k, d, _ = stochastic_kdj(df, window, smooth)
        buy = self.crossover(k, d) & (k < lower)
        sell = self.crossunder(k, d) & (k > upper)
        return self.signals_from_conditions(buy, sell)

