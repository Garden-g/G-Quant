export function formatPercent(value: number, digits = 2): string {
  return `${(value * 100).toFixed(digits)}%`;
}

export function formatNumber(value: number, digits = 2): string {
  return value.toFixed(digits);
}

export function cnMetricLabel(key: string): string {
  const mapping: Record<string, string> = {
    annual_return: "年化收益",
    total_return: "总收益",
    sharpe_ratio: "夏普比率",
    max_drawdown: "最大回撤",
    win_rate: "胜率",
    profit_loss_ratio: "盈亏比",
    trade_count: "交易次数",
    sortino_ratio: "Sortino",
    calmar_ratio: "Calmar",
  };
  return mapping[key] ?? key;
}

