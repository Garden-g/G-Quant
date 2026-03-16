"""策略基类与公共辅助逻辑。"""

from __future__ import annotations

from abc import ABC, abstractmethod

import pandas as pd


class BaseStrategy(ABC):
    """所有策略的抽象基类。

    约束统一接口有两个好处：
    1. 注册表可以批量展开实例，而不需要为每个策略写特殊分支。
    2. 回测器只关心“拿到一个动作信号序列”，不关心具体指标公式。
    """

    strategy_type: str = ""
    category: str = ""
    description: str = ""

    def __init__(self, instance_name: str, parameters: dict[str, object]) -> None:
        self.instance_name = instance_name
        self.parameters = parameters

    @abstractmethod
    def generate_signals(self, df: pd.DataFrame) -> pd.Series:
        """基于输入行情生成动作信号。

        Returns:
            一个与 df 同长度的 ``Series``。
            取值约定为：`1=买入`、`-1=卖出`、`0=无动作`。
        """

    @staticmethod
    def empty_signal(df: pd.DataFrame) -> pd.Series:
        """返回空信号序列。"""

        return pd.Series(0, index=df.index, dtype="int64")

    @staticmethod
    def crossover(left: pd.Series, right: pd.Series) -> pd.Series:
        """判断左序列上穿右序列。"""

        return (left > right) & (left.shift(1) <= right.shift(1))

    @staticmethod
    def crossunder(left: pd.Series, right: pd.Series) -> pd.Series:
        """判断左序列下穿右序列。"""

        return (left < right) & (left.shift(1) >= right.shift(1))

    @staticmethod
    def signals_from_conditions(buy_condition: pd.Series, sell_condition: pd.Series) -> pd.Series:
        """把布尔条件转换为动作信号。

        这里不直接输出持仓状态，而是输出“事件信号”。
        原因是持仓、锁仓、涨跌停和停牌处理都应该由回测器统一接管。
        """

        signals = pd.Series(0, index=buy_condition.index, dtype="int64")
        signals.loc[buy_condition.fillna(False)] = 1
        signals.loc[sell_condition.fillna(False)] = -1
        return signals

