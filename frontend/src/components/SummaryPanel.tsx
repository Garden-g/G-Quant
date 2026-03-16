import { formatNumber, formatPercent } from "../lib/format";
import type { BacktestResponse } from "../types/api";

interface Props {
  data: BacktestResponse;
  onAnalyze: () => void;
  analysisDisabled: boolean;
  analysisLoading: boolean;
}

export function SummaryPanel({ data, onAnalyze, analysisDisabled, analysisLoading }: Props) {
  const best = data.best_strategy;
  const lotSize = data.features?.lot_size ?? 100;
  const equityBasis = data.features?.equity_basis ?? 100000;
  const isResearchMode = data.features?.mode === "research";
  const capitalConstrained = data.features?.capital_constrained ?? false;
  const modeCopy = isResearchMode
    ? `当前为策略验证模式：不受本金限制，按 ${lotSize} 股标准仓位回测，净值按 ${equityBasis.toLocaleString("zh-CN")} 基准归一化展示。`
    : capitalConstrained
      ? "当前为资金约束模式：净值会受到本金和成交单位限制。"
      : "当前回测已应用统一研究口径。";

  return (
    <section className="summary-panel">
      <div className="summary-header">
        <div>
          <p className="eyebrow">最佳策略推荐</p>
          <h2>{best?.instance_name ?? "暂无可用策略"}</h2>
          <p className="subtle">
            {data.stock_info.name} / {data.stock_info.ts_code} / {data.period.start_date} 至 {data.period.end_date}
          </p>
          <p className="subtle">{modeCopy}</p>
        </div>
        <button className="secondary-button" disabled={analysisDisabled || analysisLoading} onClick={onAnalyze}>
          {analysisLoading ? "分析生成中..." : "AI 分析"}
        </button>
      </div>
      <div className="metric-grid">
        <article>
          <span>综合评分</span>
          <strong>{best ? formatNumber(best.composite_score, 1) : "--"}</strong>
        </article>
        <article>
          <span>年化收益</span>
          <strong className="positive">{best ? formatPercent(best.annual_return) : "--"}</strong>
        </article>
        <article>
          <span>夏普比率</span>
          <strong>{best ? formatNumber(best.sharpe_ratio) : "--"}</strong>
        </article>
        <article>
          <span>最大回撤</span>
          <strong className="negative">{best ? formatPercent(best.max_drawdown) : "--"}</strong>
        </article>
      </div>
      {data.warning.length > 0 && (
        <div className="warning-list">
          {data.warning.map((item) => (
            <p key={item}>⚠ {item}</p>
          ))}
        </div>
      )}
    </section>
  );
}
