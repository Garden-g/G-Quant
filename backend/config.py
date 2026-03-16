"""项目全局配置。"""

from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"
LOG_DIR = BASE_DIR / "logs"

STOCK_DAILY_DIR = BASE_DIR / "stock_dailyData"
STOCK_ADJ_DIR = BASE_DIR / "stock_adjData"
STOCK_SUSPEND_DIR = BASE_DIR / "stock_suspendData"
STOCK_LIMIT_DIR = BASE_DIR / "stock_limitData"
STOCK_BASIC_PATH = BASE_DIR / "stock_basic.json"

INITIAL_CAPITAL = 100_000.0
COMMISSION_RATE = 0.0003
STAMP_DUTY_RATE = 0.001
SLIPPAGE_RATE = 0.0005
MAX_WORKERS = 8
DEFAULT_YEARS = 3
DEFAULT_SETTLEMENT_MODE = "T+1"
RISK_FREE_RATE = 0.02

API_TITLE = "Quantitative Trading Backtester"
API_VERSION = "1.0.0"

DEFAULT_FRONTEND_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip()
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-reasoner").strip()
TUSHARE_API_KEY = os.getenv("TUSHARE_API_KEY", "").strip()
TUSHARE_TOKEN = TUSHARE_API_KEY

CACHE_TTL_SECONDS = 60 * 15
BACKTEST_POLL_INTERVAL_MS = 500
BACKTEST_JOB_RETENTION_SECONDS = 60 * 60
DATA_SYNC_REQUEST_INTERVAL_SECONDS = 0.35
DATA_SYNC_BATCH_PAUSE_EVERY = 100
DATA_SYNC_BATCH_PAUSE_SECONDS = 10.0
DATA_SYNC_RETRY_TIMES = 2
