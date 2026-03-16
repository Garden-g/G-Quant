"""Dual Thrust 经典突破策略。"""

from __future__ import annotations

import pandas as pd

from backend.strategies.base import BaseStrategy


class DualThrustStrategy(BaseStrategy):
    """使用前 N 日波动区间推导上下轨。"""

    strategy_type = "DualThrust"
    category = "经典系统"
    description = "价格突破 Dual Thrust 上轨买入，跌破下轨卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        k1 = float(self.parameters["k1"])
        k2 = float(self.parameters["k2"])
        hh = df["adj_high"].rolling(window=window, min_periods=window).max().shift(1)
        ll = df["adj_low"].rolling(window=window, min_periods=window).min().shift(1)
        hc = df["adj_close"].rolling(window=window, min_periods=window).max().shift(1)
        lc = df["adj_close"].rolling(window=window, min_periods=window).min().shift(1)
        range_value = pd.concat([hh - lc, hc - ll], axis=1).max(axis=1)
        upper = df["adj_open"] + k1 * range_value
        lower = df["adj_open"] - k2 * range_value
        buy = self.crossover(df["adj_close"], upper)
        sell = self.crossunder(df["adj_close"], lower)
        return self.signals_from_conditions(buy, sell)

