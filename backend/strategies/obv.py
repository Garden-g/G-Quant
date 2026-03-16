"""OBV 量价策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import obv, sma
from backend.strategies.base import BaseStrategy


class ObvStrategy(BaseStrategy):
    """OBV 上穿均线且价格站上均线买入，反向卖出。"""

    strategy_type = "OBV"
    category = "量价"
    description = "OBV 与价格同时转强买入，反向卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        obv_value = obv(df)
        obv_ma = sma(obv_value, window)
        price_ma = sma(df["adj_close"], window)
        buy = self.crossover(obv_value, obv_ma) & (df["adj_close"] > price_ma)
        sell = self.crossunder(obv_value, obv_ma) | (df["adj_close"] < price_ma)
        return self.signals_from_conditions(buy, sell)

