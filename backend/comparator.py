"""策略批量回测与评分比较器。"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable

import pandas as pd

from backend import config
from backend.engine.backtester import Backtester
from backend.logging_utils import setup_logger
from backend.models import BestStrategySummary, RankingItem, RankingStatus
from backend.strategies.registry import build_strategy_registry


LOGGER = setup_logger("backend.comparator", "backend.log")


class StrategyComparator:
    """并发执行全部策略，并输出统一排名结果。"""

    def __init__(self, max_workers: int = config.MAX_WORKERS) -> None:
        self.max_workers = max_workers
        self.backtester = Backtester()
        self.strategies = build_strategy_registry()

    def run_all(
        self,
        df: pd.DataFrame,
        settlement_mode: str = config.DEFAULT_SETTLEMENT_MODE,
        progress_callback: Callable[[int, int, str], None] | None = None,
    ) -> list[RankingItem]:
        """并发执行全部策略。

        Args:
            df: 输入行情数据。
            settlement_mode: T+N 结算模式。
            progress_callback: 每完成一个策略实例时回调一次。
                回调参数分别为：已完成数量、总数量、当前策略名。
        """

        LOGGER.info(
            "开始批量回测 | strategy_count=%s | settlement_mode=%s",
            len(self.strategies),
            settlement_mode,
        )
        results: list[RankingItem] = []
        total = len(self.strategies)
        completed = 0
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(self._run_single_strategy, strategy, df, settlement_mode): strategy
                for strategy in self.strategies
            }
            for future in as_completed(futures):
                result = future.result()
                results.append(result)
                completed += 1
                if progress_callback:
                    progress_callback(completed, total, result.instance_name)

        ranked = self._apply_scores(results)
        LOGGER.info("完成批量回测 | result_count=%s", len(ranked))
        return ranked

    def best_strategy(self, rankings: list[RankingItem]) -> BestStrategySummary | None:
        """从排行榜中提取最佳策略摘要。"""

        best = next((item for item in rankings if item.rank == 1), None)
        if not best:
            return None
        return BestStrategySummary(
            instance_name=best.instance_name,
            strategy_type=best.strategy_type,
            category=best.category,
            composite_score=best.composite_score,
            annual_return=best.metrics.annual_return,
            sharpe_ratio=best.metrics.sharpe_ratio,
            max_drawdown=best.metrics.max_drawdown,
        )

    def _run_single_strategy(
        self,
        strategy: object,
        df: pd.DataFrame,
        settlement_mode: str,
    ) -> RankingItem:
        """运行单个策略，并对异常做隔离。"""

        try:
            signals = strategy.generate_signals(df).fillna(0).clip(-1, 1).astype(int)
            return self.backtester.run(
                df=df,
                signals=signals,
                instance_name=strategy.instance_name,
                strategy_type=strategy.strategy_type,
                category=strategy.category,
                description=strategy.description,
                parameters=strategy.parameters,
                settlement_mode=settlement_mode,
            )
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception(
                "策略执行失败 | instance=%s | error=%s",
                getattr(strategy, "instance_name", "unknown"),
                exc,
            )
            return RankingItem(
                instance_name=getattr(strategy, "instance_name", "unknown"),
                strategy_type=getattr(strategy, "strategy_type", "unknown"),
                category=getattr(strategy, "category", "unknown"),
                description=getattr(strategy, "description", "策略执行失败"),
                parameters=getattr(strategy, "parameters", {}),
                metrics={"annual_return": 0.0},
                status=RankingStatus.FAILED,
                skip_reason=str(exc),
            )

    def _apply_scores(self, results: list[RankingItem]) -> list[RankingItem]:
        """根据规则为有效策略计算综合分并排序。"""

        valid = [item for item in results if item.status == RankingStatus.OK]
        candidates = valid or [item for item in results if item.status != RankingStatus.FAILED]
        if not candidates:
            return results

        sharpe_scores = self._normalize([item.metrics.sharpe_ratio for item in candidates])
        annual_scores = self._normalize([item.metrics.annual_return for item in candidates])
        drawdown_scores = self._normalize([-abs(item.metrics.max_drawdown) for item in candidates])
        calmar_scores = self._normalize([item.metrics.calmar_ratio for item in candidates])
        win_scores = [item.metrics.win_rate * 100 for item in candidates]
        pl_scores = self._normalize([item.metrics.profit_loss_ratio for item in candidates])

        for index, item in enumerate(candidates):
            item.composite_score = round(
                sharpe_scores[index] * 0.30
                + annual_scores[index] * 0.25
                + drawdown_scores[index] * 0.20
                + calmar_scores[index] * 0.10
                + win_scores[index] * 0.10
                + pl_scores[index] * 0.05,
                2,
            )

        ranked_candidates = sorted(candidates, key=lambda item: item.composite_score, reverse=True)
        for rank, item in enumerate(ranked_candidates, start=1):
            item.rank = rank

        skipped_or_failed = [item for item in results if item not in ranked_candidates]
        return ranked_candidates + skipped_or_failed

    @staticmethod
    def _normalize(values: list[float]) -> list[float]:
        """把一组值缩放到 0-100。"""

        if not values:
            return []
        min_value = min(values)
        max_value = max(values)
        if min_value == max_value:
            return [100.0 for _ in values]
        return [(value - min_value) / (max_value - min_value) * 100 for value in values]
