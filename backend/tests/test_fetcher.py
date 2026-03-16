"""数据层测试。"""

from __future__ import annotations

import json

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

