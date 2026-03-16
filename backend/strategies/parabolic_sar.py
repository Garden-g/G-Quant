"""抛物线 SAR 策略。"""

from __future__ import annotations

import pandas as pd

from backend.strategies.base import BaseStrategy


def calculate_psar(df: pd.DataFrame, step: float, max_step: float) -> pd.Series:
    """计算简化版 PSAR。

    PSAR 需要逐日递推，因此这里显式写循环。
    这种写法虽然不如纯向量化短，但规则更清晰，也更接近原始定义。
    """

    high = df["adj_high"].tolist()
    low = df["adj_low"].tolist()
    psar = [low[0]]
    bull = True
    af = step
    ep = high[0]

    for index in range(1, len(df)):
        prev_psar = psar[-1]
        current_psar = prev_psar + af * (ep - prev_psar)
        if bull:
            current_psar = min(current_psar, low[index - 1], low[index])
            if low[index] < current_psar:
                bull = False
                current_psar = ep
                ep = low[index]
                af = step
            else:
                if high[index] > ep:
                    ep = high[index]
                    af = min(af + step, max_step)
        else:
            current_psar = max(current_psar, high[index - 1], high[index])
            if high[index] > current_psar:
                bull = True
                current_psar = ep
                ep = high[index]
                af = step
            else:
                if low[index] < ep:
                    ep = low[index]
                    af = min(af + step, max_step)
        psar.append(current_psar)
    return pd.Series(psar, index=df.index)


class ParabolicSarStrategy(BaseStrategy):
    """价格上穿 PSAR 买入，下穿卖出。"""

    strategy_type = "ParabolicSAR"
    category = "趋势跟踪"
    description = "价格上穿 PSAR 买入，下穿卖出。"

    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        step = float(self.parameters["step"])
        max_step = float(self.parameters["max_step"])
        psar = calculate_psar(df, step, max_step)
        buy = self.crossover(df["adj_close"], psar)
        sell = self.crossunder(df["adj_close"], psar)
        return self.signals_from_conditions(buy, sell)

