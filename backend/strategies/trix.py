"""TRIX 趋势策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import ema, trix
from backend.strategies.base import BaseStrategy


class TrixStrategy(BaseStrategy):
    """TRIX 上穿其信号线买入，下穿卖出。"""

    strategy_type = "TRIX"
    category = "趋势跟踪"
    description = "TRIX 上穿信号线买入，下穿卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        signal_window = int(self.parameters["signal_window"])
        trix_value = trix(df["adj_close"], window)
        signal_line = ema(trix_value.fillna(0.0), signal_window)
        buy = self.crossover(trix_value, signal_line)
        sell = self.crossunder(trix_value, signal_line)
        return self.signals_from_conditions(buy, sell)
