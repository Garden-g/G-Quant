"""DeepSeek 流式分析器。"""

from __future__ import annotations

import json
from collections.abc import Generator

from openai import OpenAI

from backend import config
from backend.llm.prompts import SYSTEM_PROMPT
from backend.logging_utils import setup_logger
from backend.models import AnalysisSseEvent, BacktestResponse, RankingItem


LOGGER = setup_logger("backend.llm", "backend.log")


class LlmAnalyzer:
    """DeepSeek 分析器。

    LLM 不是核心回测功能，所以这里优先保证“失败可解释、主流程不断”。
    只要 Key 缺失或远端调用失败，就返回明确错误事件，而不是让整个接口 500。
    """

    def __init__(self) -> None:
        self.enabled = bool(config.DEEPSEEK_API_KEY)
        self.client = (
            OpenAI(api_key=config.DEEPSEEK_API_KEY, base_url=config.DEEPSEEK_BASE_URL)
            if self.enabled
            else None
        )

    def stream_analysis(self, response: BacktestResponse) -> Generator[str, None, None]:
        """流式输出 SSE 文本。"""

        if not self.enabled or not self.client:
            yield self._format_event("error", "未配置 DEEPSEEK_API_KEY，AI 分析不可用。")
            return

        payload = self._build_payload(response)
        LOGGER.info(
            "开始 LLM 分析 | stock=%s | best=%s",
            response.stock_info.ts_code,
            response.best_strategy.instance_name if response.best_strategy else "none",
        )
        try:
            stream = self.client.chat.completions.create(
                model=config.DEEPSEEK_MODEL,
                stream=True,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False, indent=2)},
                ],
                timeout=30,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    yield self._format_event("chunk", delta)
            yield self._format_event("done", "")
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("LLM 分析失败 | stock=%s | error=%s", response.stock_info.ts_code, exc)
            yield self._format_event("error", f"AI 分析暂不可用：{exc}")

    def _build_payload(self, response: BacktestResponse) -> dict[str, object]:
        """把回测结果压缩成模型需要的上下文。"""

        best_type = response.best_strategy.strategy_type if response.best_strategy else None
        siblings = [
            item
            for item in response.rankings
            if item.strategy_type == best_type and item.status == "ok"
        ][:5]
        return {
            "stock_info": response.stock_info.model_dump(),
            "period": response.period.model_dump(),
            "best_strategy": response.best_strategy.model_dump() if response.best_strategy else None,
            "warnings": response.warning,
            "same_type_variants": [self._compact_ranking(item) for item in siblings],
            "best_trades": [
                trade.model_dump()
                for trade in sorted(
                    response.rankings[0].trades if response.rankings else [],
                    key=lambda trade: trade.return_rate or 0.0,
                    reverse=True,
                )[:5]
            ],
        }

    @staticmethod
    def _compact_ranking(item: RankingItem) -> dict[str, object]:
        """压缩策略排行项，避免 prompt 过长。"""

        return {
            "rank": item.rank,
            "instance_name": item.instance_name,
            "composite_score": item.composite_score,
            "metrics": item.metrics.model_dump(),
        }

    @staticmethod
    def _format_event(event_type: str, content: str) -> str:
        """序列化为 SSE 数据帧。"""

        event = AnalysisSseEvent(type=event_type, content=content)
        return f"data: {event.model_dump_json()}\n\n"

