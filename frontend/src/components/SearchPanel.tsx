import type { BacktestUiState, StockSearchItem } from "../types/api";

interface Props {
  stockInput: string;
  years: number;
  settlementMode: string;
  suggestions: StockSearchItem[];
  loading: boolean;
  progressState: BacktestUiState;
  progressPercent: number;
  completedInstances: number;
  totalInstances: number;
  progressMessage: string;
  progressError: string | null;
  pollFailureCount: number;
  canResume: boolean;
  onStockInputChange: (value: string) => void;
  onYearsChange: (value: number) => void;
  onSettlementChange: (value: string) => void;
  onSuggestionPick: (item: StockSearchItem) => void;
  onSubmit: () => void;
  onResume: () => void;
}

export function SearchPanel(props: Props) {
  const progressLabel =
    props.progressState === "idle"
      ? "等待开始"
      : props.progressState === "queued"
        ? "排队中"
        : props.progressState === "running"
          ? "正在回测策略"
          : props.progressState === "reconnecting"
            ? "连接中断，正在重连"
          : props.progressState === "completed"
            ? "已完成"
            : "回测失败";

  return (
    <section className="search-panel">
      <div className="search-copy">
        <p className="eyebrow">QuantTrader / 离线回测工作台</p>
        <h1>把一只股票拆进 91 个策略实例里，直接看哪一套参数更能活下来。</h1>
        <p className="subtle">
          数据完全来自本地 CSV。当前默认是策略验证模式：保留 A 股 100 股整手和交易成本，但不受本金门槛限制，支持切换 T+0、T+1、T+2 做对照研究。
        </p>
      </div>
      <div className="search-controls">
        <label className="field">
          <span>股票代码或名称</span>
          <input
            value={props.stockInput}
            onChange={(event) => props.onStockInputChange(event.target.value)}
            placeholder="例如：600519、600519.SH、贵州茅台"
          />
        </label>
        {props.suggestions.length > 0 && (
          <div className="suggestions">
            {props.suggestions.map((item) => (
              <button key={item.ts_code} type="button" onClick={() => props.onSuggestionPick(item)}>
                <strong>{item.name}</strong>
                <span>{item.ts_code}</span>
              </button>
            ))}
          </div>
        )}
        <div className="toolbar">
          <label className="field compact">
            <span>年限</span>
            <select value={props.years} onChange={(event) => props.onYearsChange(Number(event.target.value))}>
              {[1, 2, 3, 5].map((year) => (
                <option key={year} value={year}>
                  {year} 年
                </option>
              ))}
            </select>
          </label>
          <label className="field compact">
            <span>T+N</span>
            <select
              value={props.settlementMode}
              onChange={(event) => props.onSettlementChange(event.target.value)}
            >
              <option value="T+1">T+1</option>
              <option value="T+0">T+0</option>
              <option value="T+2">T+2</option>
            </select>
          </label>
          <button className="primary-button" type="button" onClick={props.onSubmit} disabled={props.loading}>
            {props.loading ? "回测中..." : "开始回测"}
          </button>
        </div>
        <section className="progress-panel" aria-live="polite">
          <div className="progress-header">
            <strong>回测进度</strong>
            <span>{progressLabel}</span>
          </div>
          <div
            className="progress-track"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(props.progressPercent)}
          >
            <div className="progress-fill" style={{ width: `${props.progressPercent}%` }} />
          </div>
          <div className="progress-meta">
            <span>{Math.round(props.progressPercent)}%</span>
            <span>
              已完成 {props.completedInstances} / {props.totalInstances || 0}
            </span>
          </div>
          {props.progressState === "reconnecting" && (
            <p className="progress-hint">最近连续失败 {props.pollFailureCount} 次，系统会自动继续查询当前任务。</p>
          )}
          <p className="progress-message">{props.progressError ?? (props.progressMessage || "点击开始回测后会显示实时进度。")}</p>
          {props.canResume && (
            <button className="secondary-button resume-button" type="button" onClick={props.onResume}>
              继续查询上一个任务
            </button>
          )}
        </section>
      </div>
    </section>
  );
}
