"""数据层测试。"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from backend.data.fetcher import LocalDataService


def create_daily_csv(path, ts_code: str) -> None:
    """生成测试日线数据。"""

    frame = pd.DataFrame(
        [
            {
                "ts_code": ts_code,
                "trade_date": "20240103",
                "open": 12,
                "high": 13,
                "low": 11,
                "close": 12.5,
                "pre_close": 11.2,
                "change": 1.3,
                "pct_chg": 11.0,
                "vol": 1500,
                "amount": 10000,
            },
            {
                "ts_code": ts_code,
                "trade_date": "20240102",
                "open": 11,
                "high": 12,
                "low": 10,
                "close": 11.2,
                "pre_close": 10.4,
                "change": 0.8,
                "pct_chg": 7.7,
                "vol": 0,
                "amount": 8000,
            },
            {
                "ts_code": ts_code,
                "trade_date": "20240101",
                "open": 10,
                "high": 11,
                "low": 9,
                "close": 10.4,
                "pre_close": 10,
                "change": 0.4,
                "pct_chg": 4.0,
                "vol": 1200,
                "amount": 7000,
            },
        ]
    )
    frame.to_csv(path, index=False)


def create_sparse_daily_csv(path: Path, ts_code: str) -> None:
    """生成跨年份的稀疏样本，专门用于验证过滤后索引不会错位。

    这个样本故意把最近 1 年窗口放在文件尾部，
    这样经过时间过滤后，DataFrame 会保留“非从 0 开始”的旧索引。
    如果实现仍然依赖索引对齐写回 merge 结果，就会把复权列整段写成 NaN。
    """

    frame = pd.DataFrame(
        [
            {
                "ts_code": ts_code,
                "trade_date": "20220101",
                "open": 8,
                "high": 9,
                "low": 7,
                "close": 8.5,
                "pre_close": 8.0,
                "change": 0.5,
                "pct_chg": 6.25,
                "vol": 1000,
                "amount": 5000,
            },
            {
                "ts_code": ts_code,
                "trade_date": "20230101",
                "open": 9,
                "high": 10,
                "low": 8,
                "close": 9.6,
                "pre_close": 8.5,
                "change": 1.1,
                "pct_chg": 12.94,
                "vol": 1100,
                "amount": 5500,
            },
            {
                "ts_code": ts_code,
                "trade_date": "20240101",
                "open": 10,
                "high": 11,
                "low": 9,
                "close": 10.3,
                "pre_close": 9.6,
                "change": 0.7,
                "pct_chg": 7.29,
                "vol": 1200,
                "amount": 6000,
            },
            {
                "ts_code": ts_code,
                "trade_date": "20240102",
                "open": 10.5,
                "high": 11.5,
                "low": 9.5,
                "close": 10.8,
                "pre_close": 10.3,
                "change": 0.5,
                "pct_chg": 4.85,
                "vol": 1300,
                "amount": 6500,
            },
        ]
    )
    frame.to_csv(path, index=False)


def test_load_stock_data_sorts_and_falls_back_when_adj_missing(tmp_path) -> None:
    """缺复权文件时应该回退原始价格并按日期升序输出。"""

    daily_dir = tmp_path / "daily"
    daily_dir.mkdir()
    create_daily_csv(daily_dir / "600519.SH.csv", "600519.SH")

    service = LocalDataService(
        daily_dir=daily_dir,
        adj_dir=tmp_path / "adj",
        suspend_dir=tmp_path / "suspend",
        limit_dir=tmp_path / "limit",
        stock_basic_path=tmp_path / "stock_basic.json",
    )
    data = service.load_stock_data("600519", years=5)

    assert data.stock_info.ts_code == "600519.SH"
    assert list(data.df["trade_date_str"]) == ["2024-01-01", "2024-01-02", "2024-01-03"]
    assert "缺少复权因子数据" in data.warnings[0]
    assert data.df["adj_close"].tolist() == [10.4, 11.2, 12.5]
    assert bool(data.df["is_suspended"].iloc[1]) is True


def test_load_stock_data_applies_adj_factor_and_search(tmp_path) -> None:
    """有基础信息和复权因子时应该能搜索并计算前复权价格。"""

    daily_dir = tmp_path / "daily"
    daily_dir.mkdir()
    adj_dir = tmp_path / "adj"
    adj_dir.mkdir()

    create_daily_csv(daily_dir / "000001.SZ.csv", "000001.SZ")
    pd.DataFrame(
        [
            {"trade_date": "20240101", "adj_factor": 0.5},
            {"trade_date": "20240102", "adj_factor": 0.8},
            {"trade_date": "20240103", "adj_factor": 1.0},
        ]
    ).to_csv(adj_dir / "000001.SZ.csv", index=False)

    stock_basic_path = tmp_path / "stock_basic.json"
    stock_basic_path.write_text(
        json.dumps([{"ts_code": "000001.SZ", "name": "平安银行", "industry": "银行"}], ensure_ascii=False),
        encoding="utf-8",
    )

    service = LocalDataService(
        daily_dir=daily_dir,
        adj_dir=adj_dir,
        suspend_dir=tmp_path / "suspend",
        limit_dir=tmp_path / "limit",
        stock_basic_path=stock_basic_path,
    )

    matches = service.search_stocks("平安")
    data = service.load_stock_data("平安银行", years=5)

    assert matches[0].ts_code == "000001.SZ"
    assert round(float(data.df["adj_close"].iloc[0]), 2) == 5.20
    assert data.stock_info.name == "平安银行"


def test_load_stock_data_keeps_adjusted_prices_after_recent_year_filter(tmp_path) -> None:
    """最近 N 年过滤后，复权列不应因为旧索引残留而整体错位。

    这个测试直接覆盖本次回归：
    过滤窗口会只保留最后两行，若实现没 reset_index，
    merge 结果写回时会按旧索引对齐，导致 adj_factor/adj_close 全变成 NaN。
    """

    daily_dir = tmp_path / "daily"
    daily_dir.mkdir()
    adj_dir = tmp_path / "adj"
    adj_dir.mkdir()

    create_sparse_daily_csv(daily_dir / "002299.SZ.csv", "002299.SZ")
    pd.DataFrame(
        [
            {"trade_date": "20220101", "adj_factor": 1.6},
            {"trade_date": "20230101", "adj_factor": 1.8},
            {"trade_date": "20240101", "adj_factor": 2.0},
            {"trade_date": "20240102", "adj_factor": 2.2},
        ]
    ).to_csv(adj_dir / "002299.SZ.csv", index=False)

    stock_basic_path = tmp_path / "stock_basic.json"
    stock_basic_path.write_text(
        json.dumps([{"ts_code": "002299.SZ", "name": "圣农发展", "industry": "农牧"}], ensure_ascii=False),
        encoding="utf-8",
    )

    service = LocalDataService(
        daily_dir=daily_dir,
        adj_dir=adj_dir,
        suspend_dir=tmp_path / "suspend",
        limit_dir=tmp_path / "limit",
        stock_basic_path=stock_basic_path,
    )

    data = service.load_stock_data("002299.SZ", years=1)

    assert data.df["trade_date_str"].tolist() == ["2024-01-01", "2024-01-02"]
    assert data.df["adj_factor"].notna().all()
    assert data.df["adj_open"].notna().all()
    assert data.df["adj_close"].notna().all()
    assert round(float(data.df["adj_factor"].iloc[0]), 2) == 2.0
    assert round(float(data.df["adj_close"].iloc[0]), 4) == round(10.3 * (2.0 / 2.2), 4)
