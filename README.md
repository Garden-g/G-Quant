# 量化交易回测平台

> 本项目仅用于学习与研究，不构成任何投资建议。

这是一个基于本地 A 股历史数据的量化交易回测平台。系统会在本地读取股票日线数据，批量运行 91 个策略实例，输出综合评分排行榜、净值/回撤/K 线/雷达图，以及可选的 DeepSeek AI 分析报告。

## 技术栈

- 后端：Python + FastAPI
- 数据处理：Pandas + NumPy
- 前端：React + TypeScript + Vite
- 图表：Chart.js + lightweight-charts
- LLM：DeepSeek（通过 OpenAI 兼容 SDK 调用）

## 目录结构

```text
.
├── backend/                 # 后端服务
├── frontend/                # React 前端
├── stock_dailyData/         # 已有本地日线数据
├── stock_adjData/           # 初始化后生成：复权因子
├── stock_suspendData/       # 初始化后生成：停复牌
├── stock_limitData/         # 初始化后生成：涨跌停
├── stock_basic.json         # 初始化后生成：股票基础信息
├── init_data.py             # 数据初始化脚本
└── CONTEXT.md               # 项目上下文说明
```

## 环境变量

- `TUSHARE_API_KEY`
  初始化本地数据时必须提供。
- `DEEPSEEK_API_KEY`
  启用 AI 分析时必须提供。
- `DEEPSEEK_BASE_URL`
  可选，默认 `https://api.deepseek.com`。

## 启动步骤

### 1. 安装后端依赖

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r backend/requirements.txt
```

### 2. 初始化辅助数据

如果你已经有 `stock_dailyData/`，仍建议执行一次增量初始化，以补齐复权、停牌、涨跌停和股票基础信息：

```bash
python init_data.py --mode incremental
```

### 3. 启动后端

```bash
python -m uvicorn backend.main:app --reload
```

### 4. 启动前端

```bash
cd frontend
npm install
npm run dev
```

前端开发地址默认为 `http://localhost:5173`，并通过 Vite 代理访问后端 `/api`。

## 测试

### 后端

```bash
pytest backend/tests
```

### 前端

```bash
cd frontend
npm test -- --run
```

## 功能范围

- 本地股票搜索
- 单股票多策略批量回测
- 回测任务后台执行与前端实时进度条
- T+0 / T+1 / T+2 交易模式切换
- 91 个策略实例统一评分与排名
- 净值、回撤、K 线、雷达图展示
- SSE 流式 AI 分析
- 手动触发的全市场辅助数据同步任务
- 关键操作日志落盘

## 注意事项

- 当前仓库自带的日线数据最新日期停在 `2024-10-09`，系统会如实返回实际数据截止日期。
- 如果 `DEEPSEEK_API_KEY` 未配置，核心回测功能仍可使用，但 AI 分析按钮会禁用。
