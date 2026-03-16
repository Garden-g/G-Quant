"""本地数据初始化脚本。

这个脚本现在只做一件事：复用后端的数据同步服务，
把 Tushare 的辅助数据慢速拉取到本地。
"""

from __future__ import annotations

import argparse
from backend.data.syncer import default_sync_service
from backend.logging_utils import setup_logger


LOGGER = setup_logger("init_data", "init_data.log")


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""

    parser = argparse.ArgumentParser(description="初始化量化回测平台本地数据。")
    parser.add_argument(
        "--mode",
        choices=["full", "incremental"],
        default="full",
        help="full 表示全量初始化，incremental 表示只补最近一段时间的数据。",
    )
    return parser.parse_args()


def main() -> None:
    """初始化入口。"""

    args = parse_args()
    LOGGER.info("初始化开始 | mode=%s", args.mode)
    summary = default_sync_service.sync_all_market(mode=args.mode)
    LOGGER.info("初始化完成 | mode=%s | summary=%s", args.mode, summary)


if __name__ == "__main__":
    main()
