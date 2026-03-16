"""Tushare 辅助数据同步服务。

这个模块负责把辅助数据同步逻辑从脚本和 API 中抽出来复用。
它只同步本轮需求点名的四类数据：
1. 股票基础信息 `stock_basic.json`
2. 复权因子 `stock_adjData/`
3. 停复牌 `stock_suspendData/`
4. 涨跌停 `stock_limitData/`
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import tushare as ts

from backend import config
from backend.logging_utils import setup_logger


LOGGER = setup_logger("backend.syncer", "init_data.log")

ProgressCallback = Callable[[int, int, str | None, str], None]


class TushareDataSyncService:
    """Tushare 辅助数据同步服务。"""

    def __init__(self) -> None:
        self.request_interval = config.DATA_SYNC_REQUEST_INTERVAL_SECONDS
        self.batch_pause_every = config.DATA_SYNC_BATCH_PAUSE_EVERY
        self.batch_pause_seconds = config.DATA_SYNC_BATCH_PAUSE_SECONDS
        self.retry_times = config.DATA_SYNC_RETRY_TIMES

    def ensure_directories(self) -> None:
        """创建同步目录。"""

        for path in (config.STOCK_ADJ_DIR, config.STOCK_SUSPEND_DIR, config.STOCK_LIMIT_DIR):
            Path(path).mkdir(parents=True, exist_ok=True)

    def get_pro_client(self):
        """获取 Tushare Pro 客户端。

        Raises:
            RuntimeError: 当未配置 `TUSHARE_API_KEY` 时抛出。
        """

        if not config.TUSHARE_API_KEY:
            raise RuntimeError("未检测到 TUSHARE_API_KEY，无法执行 Tushare 数据同步。")
        ts.set_token(config.TUSHARE_API_KEY)
        return ts.pro_api()

    def fetch_market_stock_basic(self, pro) -> list[dict[str, object]]:
        """获取当前在市 A 股列表。"""

        fields = "ts_code,symbol,name,area,industry,list_date"
        df = pro.stock_basic(exchange="", list_status="L", fields=fields)
        df = df.sort_values("ts_code").reset_index(drop=True)
        records = df.to_dict(orient="records")
        with config.STOCK_BASIC_PATH.open("w", encoding="utf-8") as file:
            json.dump(records, file, ensure_ascii=False, indent=2)
        return records

    def sync_all_market(
        self,
        *,
        progress_callback: ProgressCallback | None = None,
        mode: str = "full",
    ) -> dict[str, int]:
        """按当前全市场股票列表同步全部辅助数据。

        Returns:
            一个简单汇总，用于日志或脚本输出。
        """

        self.ensure_directories()
        pro = self.get_pro_client()
        stock_records = self.fetch_market_stock_basic(pro)
        total = len(stock_records)
        completed = 0
        failed = 0

        for record in stock_records:
            ts_code = str(record["ts_code"])
            completed += 1
            LOGGER.info("开始同步辅助数据 | stock=%s | completed=%s | total=%s", ts_code, completed, total)
            try:
                self._sync_single_stock(pro, ts_code, mode=mode)
                message = f"正在同步辅助数据：{ts_code}"
            except Exception as exc:  # noqa: BLE001
                failed += 1
                message = f"同步失败，继续下一只：{ts_code}"
                LOGGER.exception(
                    "单只股票辅助数据同步失败 | stock=%s | completed=%s | total=%s | error=%s",
                    ts_code,
                    completed,
                    total,
                    exc,
                )

            if progress_callback:
                progress_callback(completed, total, ts_code, message)

            if completed % self.batch_pause_every == 0:
                LOGGER.info(
                    "批量暂停节流 | completed=%s | total=%s | pause_seconds=%s",
                    completed,
                    total,
                    self.batch_pause_seconds,
                )
                time.sleep(self.batch_pause_seconds)

        LOGGER.info("辅助数据同步完成 | total=%s | failed=%s", total, failed)
        return {"total": total, "failed": failed}

    def _sync_single_stock(self, pro, ts_code: str, *, mode: str) -> None:
        """同步单只股票的三类辅助 CSV。

        Args:
            pro: Tushare Pro 客户端。
            ts_code: Tushare 股票代码。
            mode: 同步模式，支持 `full` 和 `incremental`。

        这里把每一类文件的起始日期单独计算，是因为三类数据文件的最新日期可能不同。
        这样做可以减少无谓请求，同时保证断点续跑时不会漏掉新数据。
        """

        end_date = datetime.now().strftime("%Y%m%d")
        self._fetch_with_retry(
            lambda: pro.adj_factor(
                ts_code=ts_code,
                start_date=self._resolve_start_date(config.STOCK_ADJ_DIR / f"{ts_code}.csv", mode=mode),
            ),
            config.STOCK_ADJ_DIR / f"{ts_code}.csv",
            sort_column="trade_date",
            merge_existing=mode == "incremental",
        )
        self._fetch_with_retry(
            lambda: pro.suspend_d(
                ts_code=ts_code,
                start_date=self._resolve_start_date(config.STOCK_SUSPEND_DIR / f"{ts_code}.csv", mode=mode),
                end_date=end_date,
            ),
            config.STOCK_SUSPEND_DIR / f"{ts_code}.csv",
            sort_column="trade_date",
            merge_existing=mode == "incremental",
        )
        self._fetch_with_retry(
            lambda: pro.stk_limit(
                ts_code=ts_code,
                start_date=self._resolve_start_date(config.STOCK_LIMIT_DIR / f"{ts_code}.csv", mode=mode),
                end_date=end_date,
            ),
            config.STOCK_LIMIT_DIR / f"{ts_code}.csv",
            sort_column="trade_date",
            merge_existing=mode == "incremental",
        )

    def _fetch_with_retry(self, fetcher, target: Path, *, sort_column: str, merge_existing: bool) -> None:
        """拉取单个接口并带节流与重试。

        这里不把失败直接吞掉，是因为调用方需要知道当前股票是否失败。
        """

        last_error: Exception | None = None
        for attempt in range(1, self.retry_times + 2):
            try:
                dataframe = fetcher()
                self._write_csv(
                    dataframe,
                    target=target,
                    sort_column=sort_column,
                    merge_existing=merge_existing,
                )
                time.sleep(self.request_interval)
                return
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                LOGGER.warning("接口拉取失败，准备重试 | target=%s | attempt=%s | error=%s", target.name, attempt, exc)
                time.sleep(self.request_interval)
        if last_error:
            raise last_error

    @staticmethod
    def _resolve_start_date(target: Path, *, mode: str) -> str:
        """根据模式和本地文件推导开始日期。

        Args:
            target: 当前要写入的目标文件。
            mode: 同步模式。

        Returns:
            Tushare 所需的 `YYYYMMDD` 字符串。

        增量模式不会只取“今天”。
        原因是接口可能受停牌、节假日或前一日补数据影响，如果只查当天，很容易把应补的记录漏掉。
        这里取“本地最后日期往前回看 7 天”，既能兜住补数场景，也能把请求范围控制住。
        """

        if mode == "full" or not target.exists():
            return "20000101"

        try:
            dataframe = pd.read_csv(target)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("读取本地增量基线失败，回退全量拉取 | target=%s | error=%s", target.name, exc)
            return "20000101"

        if "trade_date" not in dataframe.columns or dataframe.empty:
            return "20000101"

        latest_trade_date = pd.to_datetime(dataframe["trade_date"].astype(str), format="%Y%m%d", errors="coerce").dropna()
        if latest_trade_date.empty:
            return "20000101"

        start_date = latest_trade_date.max() - timedelta(days=7)
        return start_date.strftime("%Y%m%d")

    @staticmethod
    def _write_csv(
        dataframe: pd.DataFrame,
        *,
        target: Path,
        sort_column: str,
        merge_existing: bool,
    ) -> None:
        """把拉取结果写入 CSV。

        即使接口返回空表，也会保留一个空 CSV 文件。
        这样下次断点续跑时可以明确知道该股票已处理过，而不是每次都重新猜测。
        """

        target.parent.mkdir(parents=True, exist_ok=True)
        if merge_existing and target.exists():
            try:
                existing = pd.read_csv(target)
                dataframe = pd.concat([existing, dataframe], ignore_index=True)
            except Exception as exc:  # noqa: BLE001
                LOGGER.warning("读取旧文件失败，将直接覆盖写入 | target=%s | error=%s", target.name, exc)
        if sort_column in dataframe.columns:
            dataframe[sort_column] = dataframe[sort_column].astype(str)
            dataframe = dataframe.sort_values(sort_column)
            dataframe = dataframe.drop_duplicates(subset=[sort_column], keep="last")
        dataframe.to_csv(target, index=False, encoding="utf-8-sig")


default_sync_service = TushareDataSyncService()
