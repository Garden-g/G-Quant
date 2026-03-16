export type RankingStatus = "ok" | "skipped" | "failed";
export type JobStatus = "queued" | "running" | "completed" | "failed";
export type BacktestUiState = "idle" | "queued" | "running" | "reconnecting" | "completed" | "failed";

export interface StockSearchItem {
  ts_code: string;
  name: string;
  industry: string | null;
}

export interface EquityPoint {
  date: string;
  value: number;
}

export interface PriceBar {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface TradeRecord {
  date: string;
  action: string;
  price: number;
  shares: number;
  return_rate?: number | null;
  holding_days?: number | null;
}

export interface Metrics {
  annual_return: number;
  total_return: number;
  sharpe_ratio: number;
  max_drawdown: number;
  win_rate: number;
  profit_loss_ratio: number;
  trade_count: number;
  sortino_ratio: number;
  calmar_ratio: number;
}

export interface RankingItem {
  rank?: number | null;
  instance_name: string;
  strategy_type: string;
  category: string;
  description: string;
  parameters: Record<string, unknown>;
  composite_score: number;
  metrics: Metrics;
  equity_curve: EquityPoint[];
  drawdown_curve: EquityPoint[];
  trades: TradeRecord[];
  status: RankingStatus;
  skip_reason?: string | null;
}

export interface BestStrategySummary {
  instance_name: string;
  strategy_type: string;
  category: string;
  composite_score: number;
  annual_return: number;
  sharpe_ratio: number;
  max_drawdown: number;
}

export interface BacktestResponse {
  stock_info: {
    ts_code: string;
    name: string;
    industry?: string | null;
  };
  period: {
    start_date: string;
    end_date: string;
    trading_days: number;
  };
  summary: {
    total_instances: number;
    valid_instances: number;
    skipped: number;
  };
  best_strategy?: BestStrategySummary | null;
  rankings: RankingItem[];
  price_series: PriceBar[];
  warning: string[];
  features: {
    llm_enabled?: boolean;
    generated_at?: string;
    mode?: string;
    lot_size?: number;
    equity_basis?: number;
    capital_constrained?: boolean;
  };
}

export interface BacktestJobStatus {
  job_id: string;
  status: JobStatus;
  progress: number;
  completed_instances: number;
  total_instances: number;
  message: string;
  result?: BacktestResponse | null;
  error?: string | null;
  created_at: string;
  finished_at?: string | null;
}

export interface DataSyncJobStatus {
  job_id: string;
  status: JobStatus;
  progress: number;
  completed_stocks: number;
  total_stocks: number;
  current_stock?: string | null;
  message: string;
  error?: string | null;
  created_at: string;
  finished_at?: string | null;
}
