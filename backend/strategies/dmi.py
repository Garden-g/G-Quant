"""DMI / ADX 趋势策略。"""

from __future__ import annotations

import pandas as pd

from backend.engine.indicators import adx
from backend.strategies.base import BaseStrategy


class DmiStrategy(BaseStrategy):
    """ADX 过滤后的 DMI 方向策略。"""

    strategy_type = "DMI"
    category = "趋势跟踪"
    description = "ADX 超阈值且 +DI 上穿 -DI 买入，反向卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        window = int(self.parameters["window"])
        threshold = float(self.parameters["threshold"])
        plus_di, minus_di, adx_value = adx(df, window)
        buy = self.crossover(plus_di, minus_di) & (adx_value >= threshold)
        sell = self.crossover(minus_di, plus_di) & (adx_value >= threshold)
        return self.signals_from_conditions(buy, sell)

