"""均值回归策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import sma
from backend.strategies.base import BaseStrategy


class MeanReversionStrategy(BaseStrategy):
    """价格偏离均值过深时低吸，回归均值附近卖出。"""

    strategy_type = "MeanReversion"
    category = "动量反转"
    description = "价格偏离均值过深时低吸，回归均值附近卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        z_threshold = float(self.parameters["z_threshold"])
        middle = sma(df["adj_close"], window)
        std = df["adj_close"].rolling(window=window, min_periods=window).std()
        zscore = (df["adj_close"] - middle) / std.replace(0, pd.NA)
        buy = self.crossover(zscore, pd.Series(-z_threshold, index=df.index))
        sell = self.crossover(zscore, pd.Series(0.0, index=df.index))
        return self.signals_from_conditions(buy, sell)

