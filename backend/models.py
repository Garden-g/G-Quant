"""后端共享数据模型。"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class RankingStatus(str, Enum):
    """策略结果状态。"""

    OK = "ok"
    SKIPPED = "skipped"
    FAILED = "failed"


class JobStatus(str, Enum):
    """后台任务状态。

    这里统一用一套状态值，便于前后端共用同一语义。
    回测任务和数据同步任务虽然目标不同，但生命周期是一样的：
    排队、运行、完成、失败。
    """

    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class StockSearchItem(BaseModel):
    """股票搜索结果。"""

    ts_code: str
    name: str
    industry: str | None = None


class PriceBar(BaseModel):
    """单个 K 线点位。"""

    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float


class EquityPoint(BaseModel):
    """净值或回撤曲线的采样点。"""

    date: str
    value: float


class TradeRecord(BaseModel):
    """单笔买卖记录。"""

    date: str
    action: str
    price: float
    shares: int
    return_rate: float | None = None
    holding_days: int | None = None


class Metrics(BaseModel):
    """策略绩效指标。"""

    annual_return: float = 0.0
    total_return: float = 0.0
    sharpe_ratio: float = 0.0
    max_drawdown: float = 0.0
    win_rate: float = 0.0
    profit_loss_ratio: float = 0.0
    trade_count: int = 0
    sortino_ratio: float = 0.0
    calmar_ratio: float = 0.0


class RankingItem(BaseModel):
    """排行榜中的单个策略结果。"""

    rank: int | None = None
    instance_name: str
    strategy_type: str
    category: str
    description: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    composite_score: float = 0.0
    metrics: Metrics
    equity_curve: list[EquityPoint] = Field(default_factory=list)
    drawdown_curve: list[EquityPoint] = Field(default_factory=list)
    trades: list[TradeRecord] = Field(default_factory=list)
    status: RankingStatus = RankingStatus.OK
    skip_reason: str | None = None


class BestStrategySummary(BaseModel):
    """最佳策略摘要。"""

    instance_name: str
    strategy_type: str
    category: str
    composite_score: float
    annual_return: float
    sharpe_ratio: float
    max_drawdown: float


class PeriodInfo(BaseModel):
    """回测区间信息。"""

    start_date: str
    end_date: str
    trading_days: int


class SummaryInfo(BaseModel):
    """回测概览信息。"""

    total_instances: int
    valid_instances: int
    skipped: int


class StockInfo(BaseModel):
    """股票基本信息。"""

    ts_code: str
    name: str
    industry: str | None = None


class BacktestFeatureInfo(BaseModel):
    """回测模式与展示语义。

    这个对象专门告诉前端“这次回测到底按什么规则跑的”，
    避免用户把研究口径误解成真实账户模拟。
    """

    llm_enabled: bool = False
    generated_at: str | None = None
    mode: str = "research"
    lot_size: int = 100
    equity_basis: float = 100_000.0
    capital_constrained: bool = False


class BacktestResponse(BaseModel):
    """`/api/backtest` 的响应结构。"""

    stock_info: StockInfo
    period: PeriodInfo
    summary: SummaryInfo
    best_strategy: BestStrategySummary | None = None
    rankings: list[RankingItem]
    price_series: list[PriceBar] = Field(default_factory=list)
    warning: list[str] = Field(default_factory=list)
    features: BacktestFeatureInfo = Field(default_factory=BacktestFeatureInfo)


class AnalysisSseEvent(BaseModel):
    """SSE 数据帧。"""

    type: str
    content: str


class BacktestJobRequest(BaseModel):
    """创建回测任务的请求。"""

    stock: str
    years: int = 3
    settlement_mode: str = "T+1"


class BacktestJobStatus(BaseModel):
    """回测后台任务状态。"""

    job_id: str
    status: JobStatus
    progress: float = 0.0
    completed_instances: int = 0
    total_instances: int = 0
    message: str = ""
    result: BacktestResponse | None = None
    error: str | None = None
    created_at: str
    finished_at: str | None = None


class DataSyncJobRequest(BaseModel):
    """创建数据同步任务的请求。"""

    scope: str = "all_market"


class DataSyncJobStatus(BaseModel):
    """数据同步后台任务状态。"""

    job_id: str
    status: JobStatus
    progress: float = 0.0
    completed_stocks: int = 0
    total_stocks: int = 0
    current_stock: str | None = None
    message: str = ""
    error: str | None = None
    created_at: str
    finished_at: str | None = None
