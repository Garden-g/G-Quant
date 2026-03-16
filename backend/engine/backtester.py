"""交易规则驱动的日线回测器。"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from backend import config
from backend.engine.metrics import build_equity_points, calculate_drawdown, calculate_metrics
from backend.models import RankingItem, RankingStatus, TradeRecord


SETTLEMENT_TO_DAYS = {
    "T+0": 0,
    "T+1": 1,
    "T+2": 2,
}


@dataclass(slots=True)
class PendingAction:
    """等待成交的动作。

    当遇到涨停、跌停或停牌时，信号不能立刻成交。
    这里用一个轻量对象保留待执行动作，直到下一个可成交交易日再尝试。
    """

    action: str
    signal_date_index: int


class Backtester:
    """日线回测器。

    这里故意使用“按日推进”的写法，而不是完全向量化。
    原因是 T+N、停牌、涨跌停、最小买入单位、次日开盘成交这些规则
    都需要显式状态机；纯向量化会把逻辑写得很难维护，也更容易出错。
    """

    def __init__(
        self,
        initial_capital: float = config.INITIAL_CAPITAL,
        research_lot_size: int = config.RESEARCH_POSITION_LOT_SIZE,
    ) -> None:
        """初始化研究型回测器。

        Args:
            initial_capital: 统一净值展示基准，不再代表真实现金余额。
            research_lot_size: 研究模式下每次建仓的标准股数。

        Raises:
            ValueError: 当标准仓位股数不是正整数时抛出。
        """

        if research_lot_size <= 0:
            raise ValueError("research_lot_size 必须大于 0。")

        self.initial_capital = float(initial_capital)
        self.research_lot_size = int(research_lot_size)

    def run(
        self,
        df: pd.DataFrame,
        signals: pd.Series,
        instance_name: str,
        strategy_type: str,
        category: str,
        description: str,
        parameters: dict[str, object],
        settlement_mode: str = config.DEFAULT_SETTLEMENT_MODE,
    ) -> RankingItem:
        """执行单个策略实例回测。"""

        settlement_days = SETTLEMENT_TO_DAYS.get(settlement_mode, 1)
        exec_signals = signals.fillna(0).astype(int).shift(1).fillna(0).astype(int)

        # 研究模式下，净值以固定基准起步，但不再受“现金不足无法建仓”限制。
        # 这样回测结果表达的是“策略方向是否有效”，而不是“当前本金能否买得起”。
        equity_value = float(self.initial_capital)
        shares = 0
        entry_cost = 0.0
        entry_index: int | None = None
        earliest_sell_index = -1
        pending: PendingAction | None = None
        trades: list[TradeRecord] = []
        equity_values: list[float] = []
        previous_close: float | None = None

        for index, row in enumerate(df.itertuples()):
            desired_signal = int(exec_signals.iloc[index])
            trade_date = row.trade_date.strftime("%Y-%m-%d")
            can_trade = not bool(row.is_suspended)
            can_buy_today = can_trade and not bool(row.is_limit_up)
            can_sell_today = can_trade and not bool(row.is_limit_down)
            open_price = float(row.adj_open)
            close_price = float(row.adj_close)
            executed_buy_today = False
            executed_sell_today = False

            if desired_signal == 1 and shares == 0:
                pending = PendingAction(action="buy", signal_date_index=index)
            elif desired_signal == -1 and shares > 0 and index >= earliest_sell_index:
                pending = PendingAction(action="sell", signal_date_index=index)

            if pending and pending.action == "buy" and shares == 0 and can_buy_today:
                executed_price = open_price * (1 + config.SLIPPAGE_RATE)
                shares = self.research_lot_size
                gross_amount = shares * executed_price
                commission = max(gross_amount * config.COMMISSION_RATE, 5.0)
                entry_cost = gross_amount + commission
                entry_index = index
                earliest_sell_index = index + settlement_days
                # 买入日需要把“开盘成交到收盘”的浮动盈亏和买入佣金一起折算进净值。
                equity_value += shares * (close_price - executed_price) - commission
                trades.append(
                    TradeRecord(
                        date=trade_date,
                        action="buy",
                        price=round(executed_price, 4),
                        shares=shares,
                    )
                )
                pending = None
                executed_buy_today = True

            if pending and pending.action == "sell" and shares > 0 and index >= earliest_sell_index and can_sell_today:
                executed_price = open_price * (1 - config.SLIPPAGE_RATE)
                gross_amount = shares * executed_price
                commission = max(gross_amount * config.COMMISSION_RATE, 5.0)
                stamp_duty = gross_amount * config.STAMP_DUTY_RATE
                pnl_rate = (
                    (gross_amount - commission - stamp_duty - entry_cost) / entry_cost if entry_cost else 0.0
                )
                holding_days = index - entry_index if entry_index is not None else None
                # 卖出日只补“前一收盘到今日开盘卖出”的盈亏差，
                # 因为持仓期间的昨收到今收盘涨跌已经在前面的日度净值里计入过了。
                reference_close = previous_close if previous_close is not None else executed_price
                equity_value += shares * (executed_price - reference_close) - commission - stamp_duty
                trades.append(
                    TradeRecord(
                        date=trade_date,
                        action="sell",
                        price=round(executed_price, 4),
                        shares=shares,
                        return_rate=round(float(pnl_rate), 6),
                        holding_days=holding_days,
                    )
                )
                shares = 0
                entry_cost = 0.0
                entry_index = None
                pending = None
                executed_sell_today = True

            # 如果今天持仓且没有在今天开/平仓，就按昨收到今收盘的日度浮盈亏推进净值。
            if shares > 0 and not executed_buy_today and not executed_sell_today:
                reference_close = previous_close if previous_close is not None else close_price
                equity_value += shares * (close_price - reference_close)

            equity_values.append(equity_value)
            previous_close = close_price

        equity = pd.Series(equity_values, index=df.index, dtype="float64")
        drawdown = calculate_drawdown(equity)
        metrics = calculate_metrics(equity, trades)
        status = RankingStatus.OK
        skip_reason = None
        if metrics.trade_count < 5:
            status = RankingStatus.SKIPPED
            skip_reason = "样本不足：成交笔数少于 5 笔。"

        return RankingItem(
            instance_name=instance_name,
            strategy_type=strategy_type,
            category=category,
            description=description,
            parameters=parameters,
            metrics=metrics,
            equity_curve=build_equity_points(df["trade_date"], equity),
            drawdown_curve=build_equity_points(df["trade_date"], drawdown),
            trades=trades,
            status=status,
            skip_reason=skip_reason,
        )
