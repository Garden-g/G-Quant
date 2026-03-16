"""Supertrend 策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import atr
from backend.strategies.base import BaseStrategy


def calculate_supertrend(df: pd.DataFrame, window: int, multiplier: float) -> tuple[pd.Series, pd.Series]:
    """计算 Supertrend 主线与趋势方向。"""

    hl2 = (df["adj_high"] + df["adj_low"]) / 2
    atr_value = atr(df, window)
    upper_basic = hl2 + multiplier * atr_value
    lower_basic = hl2 - multiplier * atr_value

    upper_band = upper_basic.copy()
    lower_band = lower_basic.copy()
    trend = pd.Series(True, index=df.index)

    for index in range(1, len(df)):
        upper_band.iloc[index] = (
            upper_basic.iloc[index]
            if df["adj_close"].iloc[index - 1] > upper_band.iloc[index - 1]
            else min(upper_basic.iloc[index], upper_band.iloc[index - 1])
        )
        lower_band.iloc[index] = (
            lower_basic.iloc[index]
            if df["adj_close"].iloc[index - 1] < lower_band.iloc[index - 1]
            else max(lower_basic.iloc[index], lower_band.iloc[index - 1])
        )
        if df["adj_close"].iloc[index] > upper_band.iloc[index - 1]:
            trend.iloc[index] = True
        elif df["adj_close"].iloc[index] < lower_band.iloc[index - 1]:
            trend.iloc[index] = False
        else:
            trend.iloc[index] = trend.iloc[index - 1]
    line = pd.Series(index=df.index, dtype="float64")
    line.loc[trend] = lower_band.loc[trend]
    line.loc[~trend] = upper_band.loc[~trend]
    return line, trend


class SupertrendStrategy(BaseStrategy):
    """价格上穿 Supertrend 买入，下穿卖出。"""

    strategy_type = "Supertrend"
    category = "趋势跟踪"
    description = "价格站上 Supertrend 买入，跌破卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        multiplier = float(self.parameters["multiplier"])
        line, _ = calculate_supertrend(df, window, multiplier)
        buy = self.crossover(df["adj_close"], line)
        sell = self.crossunder(df["adj_close"], line)
        return self.signals_from_conditions(buy, sell)

