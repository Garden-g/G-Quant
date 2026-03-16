"""三重确认组合策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import adx, ema, rsi
from backend.strategies.base import BaseStrategy


class TripleConfirmStrategy(BaseStrategy):
    """趋势、强度、动量三重确认后入场。"""

    strategy_type = "TripleConfirm"
    category = "组合策略"
    description = "EMA 趋势、RSI 动量和 ADX 强度三重确认买入，任一失效卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        short_window = int(self.parameters["short_window"])
        long_window = int(self.parameters["long_window"])
        rsi_window = int(self.parameters["rsi_window"])
        rsi_threshold = float(self.parameters["rsi_threshold"])
        adx_window = int(self.parameters["adx_window"])
        adx_threshold = float(self.parameters["adx_threshold"])
        short_ema = ema(df["adj_close"], short_window)
        long_ema = ema(df["adj_close"], long_window)
        rsi_value = rsi(df["adj_close"], rsi_window)
        plus_di, minus_di, adx_value = adx(df, adx_window)
        buy = (
            self.crossover(short_ema, long_ema)
            & (rsi_value >= rsi_threshold)
            & (plus_di > minus_di)
            & (adx_value >= adx_threshold)
        )
        sell = self.crossunder(short_ema, long_ema) | (rsi_value < rsi_threshold) | (minus_di > plus_di)
        return self.signals_from_conditions(buy, sell)

