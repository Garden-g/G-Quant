# QuantitativeTrading Context

## 这个项目是做什么的

这个项目是一个基于本地 A 股历史数据的量化交易回测平台。
核心目标是让用户输入股票代码或名称后，快速读取本地行情数据，批量运行 91 个策略实例，输出排行榜、图表和 AI 分析报告。

## 入口在哪里

- 后端入口：[backend/main.py](D:/Coding_Project/QuantitativeTrading/backend/main.py)
- 前端入口：[frontend/src/main.tsx](D:/Coding_Project/QuantitativeTrading/frontend/src/main.tsx)
- 数据初始化入口：[init_data.py](D:/Coding_Project/QuantitativeTrading/init_data.py)

## 请求和任务如何流转

1. 前端发起 `/api/stock/search` 搜索股票。
2. 前端发起 `POST /api/backtest/jobs` 创建回测任务，再轮询 `GET /api/backtest/jobs/{job_id}` 获取实时进度。
3. 后端通过 `backend/data/fetcher.py` 解析股票、读取本地 CSV、补充复权/停牌/涨跌停信息。
4. 后端通过 `backend/strategies/registry.py` 展开全部策略实例。
5. `backend/comparator.py` 并发运行策略与回测，并把已完成策略数回传给任务管理器。
6. `backend/engine/metrics.py` 计算绩效指标并完成评分排序。
7. 前端任务完成后渲染排行榜、图表和详情面板。
8. 用户点击 AI 分析后，后端通过 `/api/analysis` 走 SSE 流式输出 Markdown。
9. 如需补齐辅助数据，调用 `POST /api/data-sync/jobs` 创建同步任务，再轮询 `GET /api/data-sync/jobs/{job_id}` 查看进度。

## 关键模块职责

- `backend/config.py`
  负责全局常量、路径、费用率、默认参数与环境变量读取。
- `backend/data/fetcher.py`
  负责股票解析、搜索、本地 CSV 读取、前复权计算和数据降级处理。
- `backend/engine/backtester.py`
  负责真实交易规则模拟，包括 T+N、涨跌停、停牌、交易成本和买卖记录。
- `backend/engine/metrics.py`
  负责计算年化、回撤、夏普、胜率等 9 项指标。
- `backend/strategies/*.py`
  负责各类策略信号生成。
- `backend/strategies/registry.py`
  负责注册全部策略实例和参数变体。
- `backend/comparator.py`
  负责并发执行、评分、排名和缓存友好返回。
- `backend/job_manager.py`
  负责内存中的回测任务和数据同步任务状态管理。
- `backend/data/syncer.py`
  负责按全市场慢速拉取 `stock_adjData/`、`stock_suspendData/`、`stock_limitData/` 和 `stock_basic.json`。
- `backend/llm/analyzer.py`
  负责 DeepSeek 提示词组装和 SSE 流式输出。
- `frontend/src/App.tsx`
  负责页面状态管理、回测任务轮询和主要交互。

## 关键数据结构

- `Metrics`
  定义在 [backend/models.py](D:/Coding_Project/QuantitativeTrading/backend/models.py)
- `TradeRecord`
  定义在 [backend/models.py](D:/Coding_Project/QuantitativeTrading/backend/models.py)
- `RankingItem`
  定义在 [backend/models.py](D:/Coding_Project/QuantitativeTrading/backend/models.py)
- `BacktestResponse`
  定义在 [backend/models.py](D:/Coding_Project/QuantitativeTrading/backend/models.py)
- `BacktestJobStatus`
  定义在 [backend/models.py](D:/Coding_Project/QuantitativeTrading/backend/models.py)
- `DataSyncJobStatus`
  定义在 [backend/models.py](D:/Coding_Project/QuantitativeTrading/backend/models.py)

## 平时新需求改哪里

- 新策略：改 `backend/strategies/` 和 `backend/strategies/registry.py`
- 改评分规则：改 `backend/comparator.py`
- 改交易规则：改 `backend/engine/backtester.py`
- 改图表或表格交互：改 `frontend/src/components/` 和 `frontend/src/charts/`
- 改 AI 分析文案：改 `backend/llm/prompts.py`

## 哪些地方不要乱碰

- `stock_dailyData/`
  这是原始本地数据目录，不能在服务运行时覆盖写入。
- `init_data.py`
  只负责离线初始化，不要在在线请求里直接调用它。
- `backend/engine/backtester.py`
  这里直接决定回测真实性，改动前必须同步检查测试。

## 如何本地运行

### 后端

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --reload
```

### 前端

```bash
cd frontend
npm install
npm run dev
```

## 如何验证

```bash
pytest backend/tests
cd frontend
npm test -- --run
```

如果要验证辅助数据同步，需要先配置 `TUSHARE_API_KEY` 再执行：

```bash
python init_data.py --mode incremental
```
