"""本地股票数据读取与解析服务。

这个模块是后端的“数据入口”。
它不直接做回测，而是负责把分散在多个目录中的 CSV 和 JSON
整理成一份适合策略和回测器使用的统一 DataFrame。

这样设计的原因是：
1. 策略层不应该知道数据文件存在哪里，否则会把文件系统耦合进指标逻辑。
2. 降级策略应该集中处理，避免每个调用者都重复判断文件是否存在。
3. 测试时可以给这个服务传入临时目录，验证解析和容错是否正确。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from backend import config
from backend.logging_utils import setup_logger
from backend.models import PriceBar, StockInfo, StockSearchItem


LOGGER = setup_logger("backend.fetcher", "backend.log")


@dataclass(slots=True)
class LoadedStockData:
    """数据层返回的聚合对象。

    Attributes:
        stock_info: 股票基础信息，供 API 直接复用。
        df: 回测主 DataFrame，已经按交易日期升序排列，并补齐常用字段。
        warnings: 数据降级过程中产生的提醒信息。

    Raises:
        ValueError: 当股票无法解析或本地日线文件不存在时，由调用方继续向上抛出。
    """

    stock_info: StockInfo
    df: pd.DataFrame
    warnings: list[str]


class LocalDataService:
    """本地数据服务。

    通过类封装路径的目的是让测试可以注入临时目录，
    不会强依赖真实项目根目录。
    """

    def __init__(
        self,
        daily_dir: Path | None = None,
        adj_dir: Path | None = None,
        suspend_dir: Path | None = None,
        limit_dir: Path | None = None,
        stock_basic_path: Path | None = None,
    ) -> None:
        self.daily_dir = daily_dir or config.STOCK_DAILY_DIR
        self.adj_dir = adj_dir or config.STOCK_ADJ_DIR
        self.suspend_dir = suspend_dir or config.STOCK_SUSPEND_DIR
        self.limit_dir = limit_dir or config.STOCK_LIMIT_DIR
        self.stock_basic_path = stock_basic_path or config.STOCK_BASIC_PATH
        self._stock_basic_cache: list[dict[str, Any]] | None = None

    def search_stocks(self, query: str, limit: int = 20) -> list[StockSearchItem]:
        """按代码或名称搜索股票。

        Args:
            query: 用户输入的关键词。
            limit: 返回条数上限。

        Returns:
            匹配到的股票列表。若基础信息未初始化，返回空列表。

        Raises:
            OSError: 当基础信息文件存在但读取失败时抛出。
        """

        if not query.strip():
            return []

        stock_basic = self._load_stock_basic()
        if not stock_basic:
            return []

        lowered = query.strip().lower()
        results: list[StockSearchItem] = []
        for item in stock_basic:
            code = str(item.get("ts_code", ""))
            name = str(item.get("name", ""))
            industry = item.get("industry")
            if lowered in code.lower() or lowered in name.lower():
                results.append(StockSearchItem(ts_code=code, name=name, industry=industry))
            if len(results) >= limit:
                break
        return results

    def resolve_stock(self, query: str) -> StockInfo:
        """把用户输入解析成唯一股票。

        解析顺序故意设计为：
        1. 先看是不是已经带后缀的 ts_code。
        2. 再看是不是 6 位数字代码。
        3. 最后才走基础信息搜索。

        这样可以优先命中最确定的输入，避免模糊搜索把用户带偏。
        """

        cleaned = query.strip()
        if not cleaned:
            raise ValueError("股票代码或名称不能为空。")

        normalized = cleaned.upper()
        if "." in normalized and len(normalized.split(".", 1)[0]) == 6:
            if (self.daily_dir / f"{normalized}.csv").exists():
                return self._build_stock_info_from_code(normalized)
            raise ValueError(f"未找到本地股票文件：{normalized}")

        if cleaned.isdigit() and len(cleaned) == 6:
            ts_code = f"{cleaned}.SH" if cleaned.startswith("6") else f"{cleaned}.SZ"
            if (self.daily_dir / f"{ts_code}.csv").exists():
                return self._build_stock_info_from_code(ts_code)
            raise ValueError(f"未找到本地股票文件：{ts_code}")

        stock_basic = self._load_stock_basic()
        if not stock_basic:
            raise ValueError("stock_basic.json 未初始化，暂时只支持直接输入股票代码。")

        exact = next((item for item in stock_basic if item.get("name") == cleaned), None)
        if exact:
            return self._build_stock_info_from_record(exact)

        fuzzy = next(
            (
                item
                for item in stock_basic
                if cleaned.lower() in str(item.get("name", "")).lower()
                or cleaned.lower() in str(item.get("ts_code", "")).lower()
            ),
            None,
        )
        if fuzzy:
            return self._build_stock_info_from_record(fuzzy)

        raise ValueError(f"无法解析股票输入：{query}")

    def load_stock_data(self, query: str, years: int) -> LoadedStockData:
        """读取单只股票的完整回测数据。

        Args:
            query: 股票代码、带后缀代码或中文名称。
            years: 需要回看的年限。

        Returns:
            组装完成的 ``LoadedStockData``。

        Raises:
            ValueError: 股票无法解析、文件不存在或过滤后没有有效数据时抛出。
            OSError: CSV/JSON 文件无法读取时抛出。
        """

        stock_info = self.resolve_stock(query)
        daily_path = self.daily_dir / f"{stock_info.ts_code}.csv"
        if not daily_path.exists():
            raise ValueError(f"未找到日线数据文件：{daily_path.name}")

        LOGGER.info("开始读取本地股票数据 | stock=%s | years=%s", stock_info.ts_code, years)
        df = pd.read_csv(daily_path)
        df["trade_date"] = pd.to_datetime(df["trade_date"].astype(str), format="%Y%m%d")
        df = df.sort_values("trade_date").reset_index(drop=True)

        latest_date = df["trade_date"].iloc[-1]
        start_date = latest_date - timedelta(days=365 * years)
        # 这里必须在时间过滤后立刻重置索引。
        # 原因是后续会把 merge 结果写回当前 df，如果保留旧索引，
        # pandas 会按“索引标签”对齐，而不是按“行位置”对齐，
        # 最终把本来能匹配到的数据整列写成 NaN。
        df = df[df["trade_date"] >= start_date].copy().reset_index(drop=True)
        if df.empty:
            raise ValueError(f"{stock_info.ts_code} 在最近 {years} 年内没有可用数据。")

        warnings: list[str] = []
        self._apply_adjusted_prices(stock_info.ts_code, df, warnings)
        self._apply_suspend_flags(stock_info.ts_code, df, warnings)
        self._apply_limit_flags(stock_info.ts_code, df, warnings)
        self._finalize_dataframe(df)

        LOGGER.info(
            "完成本地股票数据读取 | stock=%s | rows=%s | warnings=%s",
            stock_info.ts_code,
            len(df),
            len(warnings),
        )
        return LoadedStockData(stock_info=stock_info, df=df, warnings=warnings)

    def dataframe_to_price_series(self, df: pd.DataFrame) -> list[PriceBar]:
        """把 DataFrame 转成前端 K 线可直接消费的结构。"""

        return [
            PriceBar(
                date=row.trade_date.strftime("%Y-%m-%d"),
                open=float(row.adj_open),
                high=float(row.adj_high),
                low=float(row.adj_low),
                close=float(row.adj_close),
                volume=float(row.vol),
            )
            for row in df.itertuples()
        ]

    def _load_stock_basic(self) -> list[dict[str, Any]]:
        """懒加载股票基础信息。

        这个缓存非常值得做，因为：
        1. 搜索接口会高频读取。
        2. stock_basic.json 体积不大，适合驻留内存。
        """

        if self._stock_basic_cache is not None:
            return self._stock_basic_cache

        if not self.stock_basic_path.exists():
            self._stock_basic_cache = []
            return self._stock_basic_cache

        with self.stock_basic_path.open("r", encoding="utf-8") as file:
            payload = json.load(file)

        if isinstance(payload, dict):
            records = payload.get("items", [])
        else:
            records = payload
        self._stock_basic_cache = records
        return self._stock_basic_cache

    def _build_stock_info_from_code(self, ts_code: str) -> StockInfo:
        """优先从 stock_basic.json 取人类可读信息，找不到时做最小兜底。"""

        stock_basic = self._load_stock_basic()
        record = next((item for item in stock_basic if item.get("ts_code") == ts_code), None)
        if record:
            return self._build_stock_info_from_record(record)
        return StockInfo(ts_code=ts_code, name=ts_code, industry=None)

    @staticmethod
    def _build_stock_info_from_record(record: dict[str, Any]) -> StockInfo:
        """把原始记录转换为标准股票信息模型。"""

        return StockInfo(
            ts_code=str(record.get("ts_code", "")),
            name=str(record.get("name", "")),
            industry=record.get("industry"),
        )

    def _apply_adjusted_prices(self, ts_code: str, df: pd.DataFrame, warnings: list[str]) -> None:
        """应用前复权价格。

        为什么在内存中计算而不是覆盖原始 CSV：
        1. 原始数据是最可信的底层事实，应该保留。
        2. 未来如果用户想切换到后复权或原始价，不需要重新下载。
        """

        adj_path = self.adj_dir / f"{ts_code}.csv"
        if not adj_path.exists():
            warnings.append("缺少复权因子数据，已回退到原始价格。")
            df["adj_factor"] = 1.0
            for column in ("open", "high", "low", "close"):
                df[f"adj_{column}"] = df[column].astype(float)
            return

        adj_df = pd.read_csv(adj_path)
        adj_df["trade_date"] = pd.to_datetime(adj_df["trade_date"].astype(str), format="%Y%m%d")
        adj_df = adj_df[["trade_date", "adj_factor"]].drop_duplicates(subset=["trade_date"])
        merged = df.merge(adj_df, on="trade_date", how="left").reset_index(drop=True)
        # 这里显式按位置写回，避免再次触发索引对齐问题。
        df["adj_factor"] = merged["adj_factor"].ffill().bfill().fillna(1.0).to_numpy()

        latest_factor = float(df["adj_factor"].iloc[-1]) or 1.0
        scale = df["adj_factor"] / latest_factor
        for column in ("open", "high", "low", "close"):
            df[f"adj_{column}"] = df[column].astype(float).to_numpy() * scale.to_numpy()

    def _apply_suspend_flags(self, ts_code: str, df: pd.DataFrame, warnings: list[str]) -> None:
        """合并停牌信息，不存在时用成交量为 0 做弱兜底。"""

        suspend_path = self.suspend_dir / f"{ts_code}.csv"
        if suspend_path.exists():
            suspend_df = pd.read_csv(suspend_path)
            suspend_df["trade_date"] = pd.to_datetime(
                suspend_df["trade_date"].astype(str), format="%Y%m%d"
            )
            suspend_df = suspend_df[["trade_date"]].drop_duplicates()
            suspend_df["is_suspended"] = True
            merged = df.merge(suspend_df, on="trade_date", how="left").reset_index(drop=True)
            df["is_suspended"] = merged["is_suspended"].fillna(False).to_numpy()
            return

        warnings.append("缺少停牌数据，已使用成交量为 0 作为停牌弱兜底。")
        df["is_suspended"] = df["vol"].fillna(0).astype(float) <= 0

    def _apply_limit_flags(self, ts_code: str, df: pd.DataFrame, warnings: list[str]) -> None:
        """合并涨跌停信息，不存在时根据涨跌幅做近似判断。"""

        limit_path = self.limit_dir / f"{ts_code}.csv"
        if limit_path.exists():
            limit_df = pd.read_csv(limit_path)
            limit_df["trade_date"] = pd.to_datetime(
                limit_df["trade_date"].astype(str), format="%Y%m%d"
            )
            columns = [column for column in ("trade_date", "up_limit", "down_limit") if column in limit_df]
            limit_df = limit_df[columns].drop_duplicates(subset=["trade_date"])
            merged = df.merge(limit_df, on="trade_date", how="left").reset_index(drop=True)
            df["up_limit"] = merged.get("up_limit", pd.Series(index=merged.index, dtype=float)).to_numpy()
            df["down_limit"] = merged.get("down_limit", pd.Series(index=merged.index, dtype=float)).to_numpy()
            df["is_limit_up"] = (
                df["up_limit"].notna() & (df["close"].astype(float) >= df["up_limit"].astype(float))
            )
            df["is_limit_down"] = (
                df["down_limit"].notna()
                & (df["close"].astype(float) <= df["down_limit"].astype(float))
            )
            return

        warnings.append("缺少涨跌停数据，已使用涨跌幅阈值作为近似判断。")
        df["up_limit"] = None
        df["down_limit"] = None
        pct = df["pct_chg"].fillna(0).astype(float)
        df["is_limit_up"] = pct >= 9.8
        df["is_limit_down"] = pct <= -9.8

    @staticmethod
    def _finalize_dataframe(df: pd.DataFrame) -> None:
        """补齐策略与回测需要的标准字段。"""

        df["trade_date_str"] = df["trade_date"].dt.strftime("%Y-%m-%d")
        df["close_return"] = df["adj_close"].pct_change().fillna(0.0)
        df["amount"] = df.get("amount", pd.Series(index=df.index, dtype=float)).fillna(0.0).astype(float)
        df["vol"] = df["vol"].fillna(0.0).astype(float)
        df["pct_chg"] = df["pct_chg"].fillna(0.0).astype(float)


default_data_service = LocalDataService()
