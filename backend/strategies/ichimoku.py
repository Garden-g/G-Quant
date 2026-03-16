"""一目均衡表策略。"""

from __future__ import annotations

import pandas as pd

from backend.strategies.base import BaseStrategy


class IchimokuStrategy(BaseStrategy):
    """转换线/基准线交叉并结合云层过滤。"""

    strategy_type = "Ichimoku"
    category = "趋势跟踪"
    description = "转换线上穿基准线且价格站上云层买入，反向卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        conversion_window = int(self.parameters["conversion_window"])
        base_window = int(self.parameters["base_window"])
        span_b_window = int(self.parameters["span_b_window"])

        conversion = (
            df["adj_high"].rolling(conversion_window, min_periods=conversion_window).max()
            + df["adj_low"].rolling(conversion_window, min_periods=conversion_window).min()
        ) / 2
        base = (
            df["adj_high"].rolling(base_window, min_periods=base_window).max()
            + df["adj_low"].rolling(base_window, min_periods=base_window).min()
        ) / 2
        span_a = ((conversion + base) / 2).shift(base_window)
        span_b = (
            (
                df["adj_high"].rolling(span_b_window, min_periods=span_b_window).max()
                + df["adj_low"].rolling(span_b_window, min_periods=span_b_window).min()
            )
            / 2
        ).shift(base_window)
        cloud_top = pd.concat([span_a, span_b], axis=1).max(axis=1)
        cloud_bottom = pd.concat([span_a, span_b], axis=1).min(axis=1)
        buy = self.crossover(conversion, base) & (df["adj_close"] > cloud_top)
        sell = self.crossunder(conversion, base) | (df["adj_close"] < cloud_bottom)
        return self.signals_from_conditions(buy, sell)

