"""绩效指标计算。"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from backend import config
from backend.models import EquityPoint, Metrics, TradeRecord


def ensure_finite(value: float) -> float:
    """把非有限浮点数收敛为 0.0。

    指标计算里可能因为极端样本或除零边界产生 `nan/inf`。
    API 层最终要做 JSON 序列化，非有限浮点会直接触发 500，
    因此这里统一在指标出口收敛，避免单个策略污染整个回测结果。
    """

    return float(value) if math.isfinite(float(value)) else 0.0


def calculate_drawdown(equity: pd.Series) -> pd.Series:
    """计算净值对应的回撤序列。"""

    running_max = equity.cummax().replace(0, np.nan)
    return (equity / running_max - 1).fillna(0.0)


def build_equity_points(dates: pd.Series, values: pd.Series) -> list[EquityPoint]:
    """把 pandas 序列转成 API 友好的曲线点位列表。"""

    return [
        EquityPoint(date=date.strftime("%Y-%m-%d"), value=ensure_finite(float(value)))
        for date, value in zip(dates, values, strict=False)
    ]


def calculate_metrics(equity: pd.Series, trades: list[TradeRecord]) -> Metrics:
    """计算 9 项绩效指标。

    Args:
        equity: 每日净值序列，按交易日升序。
        trades: 完整的买卖记录。

    Returns:
        绩效指标对象。

    Raises:
        ValueError: 当净值序列为空时抛出。
    """

    if equity.empty:
        raise ValueError("净值序列为空，无法计算绩效指标。")

    daily_returns = equity.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)
    trading_days = max(len(equity), 1)
    total_return = float(equity.iloc[-1] / equity.iloc[0] - 1) if equity.iloc[0] else 0.0
    annual_return = float((equity.iloc[-1] / equity.iloc[0]) ** (252 / trading_days) - 1) if equity.iloc[0] else 0.0

    volatility = float(daily_returns.std(ddof=0) * math.sqrt(252))
    downside = daily_returns.where(daily_returns < 0, 0.0)
    downside_volatility = float(downside.std(ddof=0) * math.sqrt(252))
    sharpe = (annual_return - config.RISK_FREE_RATE) / volatility if volatility else 0.0
    sortino = (annual_return - config.RISK_FREE_RATE) / downside_volatility if downside_volatility else 0.0

    drawdown = calculate_drawdown(equity)
    max_drawdown = float(drawdown.min()) if not drawdown.empty else 0.0
    calmar = annual_return / abs(max_drawdown) if max_drawdown else 0.0

    sell_trades = [trade for trade in trades if trade.action == "sell" and trade.return_rate is not None]
    trade_returns = [float(trade.return_rate) for trade in sell_trades]
    wins = [value for value in trade_returns if value > 0]
    losses = [value for value in trade_returns if value < 0]
    win_rate = len(wins) / len(trade_returns) if trade_returns else 0.0
    avg_profit = float(np.mean(wins)) if wins else 0.0
    avg_loss = abs(float(np.mean(losses))) if losses else 0.0
    profit_loss_ratio = avg_profit / avg_loss if avg_loss else (avg_profit if avg_profit else 0.0)

    return Metrics(
        annual_return=ensure_finite(annual_return),
        total_return=ensure_finite(total_return),
        sharpe_ratio=ensure_finite(float(sharpe)),
        max_drawdown=ensure_finite(max_drawdown),
        win_rate=ensure_finite(win_rate),
        profit_loss_ratio=ensure_finite(float(profit_loss_ratio)),
        trade_count=len(sell_trades),
        sortino_ratio=ensure_finite(float(sortino)),
        calmar_ratio=ensure_finite(float(calmar)),
    )
