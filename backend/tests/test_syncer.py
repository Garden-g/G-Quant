"""数据同步器测试。"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from backend.data.syncer import TushareDataSyncService


def test_resolve_start_date_uses_recent_window_for_incremental(tmp_path: Path) -> None:
    """增量模式应从本地最后日期往前回看，而不是只取当天。"""

    target = tmp_path / "000001.SZ.csv"
    pd.DataFrame({"trade_date": ["20240101", "20240110"]}).to_csv(target, index=False)

    start_date = TushareDataSyncService._resolve_start_date(target, mode="incremental")

    assert start_date == "20240103"


def test_write_csv_merges_existing_rows_for_incremental(tmp_path: Path) -> None:
    """增量写入应保留旧数据并用新数据覆盖重复日期。"""

    target = tmp_path / "000001.SZ.csv"
    pd.DataFrame(
        [
            {"trade_date": "20240101", "value": 1},
            {"trade_date": "20240102", "value": 2},
        ]
    ).to_csv(target, index=False)

    TushareDataSyncService._write_csv(
        pd.DataFrame(
            [
                {"trade_date": "20240102", "value": 20},
                {"trade_date": "20240103", "value": 3},
            ]
        ),
        target=target,
        sort_column="trade_date",
        merge_existing=True,
    )

    merged = pd.read_csv(target)
    assert merged["trade_date"].astype(str).tolist() == ["20240101", "20240102", "20240103"]
    assert merged["value"].tolist() == [1, 20, 3]
