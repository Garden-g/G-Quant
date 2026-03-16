"""CCI 策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import cci
from backend.strategies.base import BaseStrategy


class CciStrategy(BaseStrategy):
    """CCI 穿越阈值进行反转交易。"""

    strategy_type = "CCI"
    category = "震荡指标"
    description = "CCI 从低位回升买入，从高位回落卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        lower = float(self.parameters["lower"])
        upper = float(self.parameters["upper"])
        indicator = cci(df, window)
        buy = self.crossover(indicator, pd.Series(lower, index=df.index))
        sell = self.crossunder(indicator, pd.Series(upper, index=df.index))
        return self.signals_from_conditions(buy, sell)

