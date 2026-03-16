import { cnMetricLabel, formatNumber, formatPercent } from "../lib/format";
import type { RankingItem } from "../types/api";

interface Props {
  item?: RankingItem | null;
}

export function StrategyDetail({ item }: Props) {
  if (!item) {
    return (
      <section className="detail-panel">
        <p className="subtle">点击排行榜中的某一行，这里会展开该策略的说明、参数和交易记录。</p>
      </section>
    );
  }

  const metricEntries = Object.entries(item.metrics);
  return (
    <section className="detail-panel">
      <div className="detail-header">
        <div>
          <p className="eyebrow">策略详情</p>
          <h3>{item.instance_name}</h3>
          <p className="subtle">{item.description}</p>
        </div>
        <div className="status-chip">{item.status}</div>
      </div>
      <div className="detail-grid">
        <article>
          <h4>参数</h4>
          <pre>{JSON.stringify(item.parameters, null, 2)}</pre>
        </article>
        <article>
          <h4>指标</h4>
          <ul className="metric-list">
            {metricEntries.map(([key, value]) => (
              <li key={key}>
                <span>{cnMetricLabel(key)}</span>
                <strong>
                  {key.includes("return") || key.includes("drawdown") || key === "win_rate"
                    ? formatPercent(Number(value))
                    : formatNumber(Number(value))}
                </strong>
              </li>
            ))}
          </ul>
        </article>
      </div>
      <div className="trade-panel">
        <h4>买卖记录</h4>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>日期</th>
                <th>动作</th>
                <th>价格</th>
                <th>股数</th>
                <th>收益率</th>
                <th>持仓天数</th>
              </tr>
            </thead>
            <tbody>
              {item.trades.map((trade, index) => (
                <tr key={`${trade.date}-${trade.action}-${index}`}>
                  <td>{trade.date}</td>
                  <td>{trade.action === "buy" ? "买入" : "卖出"}</td>
                  <td>{formatNumber(trade.price)}</td>
                  <td>{trade.shares}</td>
                  <td className={(trade.return_rate ?? 0) >= 0 ? "positive" : "negative"}>
                    {trade.return_rate != null ? formatPercent(trade.return_rate) : "--"}
                  </td>
                  <td>{trade.holding_days ?? "--"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}

