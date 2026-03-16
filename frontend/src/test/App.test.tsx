import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { BrowserRouter } from "react-router-dom";

vi.mock("../components/ChartTabs", () => ({
  ChartTabs: () => <div>ChartTabs</div>,
}));

import App from "../App";

const fetchMock = vi.fn();

Object.defineProperty(globalThis, "fetch", {
  value: fetchMock,
  writable: true,
});

function buildCompletedJob() {
  return {
    job_id: "job-1",
    status: "completed",
    progress: 100,
    completed_instances: 91,
    total_instances: 91,
    message: "回测已完成",
    created_at: "2026-03-16T18:00:00",
    finished_at: "2026-03-16T18:00:01",
    result: {
      stock_info: { ts_code: "600519.SH", name: "贵州茅台", industry: "白酒" },
      period: { start_date: "2023-01-01", end_date: "2024-01-01", trading_days: 200 },
      summary: { total_instances: 91, valid_instances: 80, skipped: 11 },
      best_strategy: {
        instance_name: "MACD(8, 21, 5)",
        strategy_type: "MACD",
        category: "趋势跟踪",
        composite_score: 88,
        annual_return: 0.15,
        sharpe_ratio: 1.2,
        max_drawdown: -0.1,
      },
      rankings: [
        {
          rank: 1,
          instance_name: "MACD(8, 21, 5)",
          strategy_type: "MACD",
          category: "趋势跟踪",
          description: "test",
          parameters: {},
          composite_score: 88,
          metrics: {
            annual_return: 0.15,
            total_return: 0.3,
            sharpe_ratio: 1.2,
            max_drawdown: -0.1,
            win_rate: 0.5,
            profit_loss_ratio: 1.4,
            trade_count: 10,
            sortino_ratio: 1.3,
            calmar_ratio: 1.5,
          },
          equity_curve: [{ date: "2023-01-01", value: 100000 }],
          drawdown_curve: [{ date: "2023-01-01", value: 0 }],
          trades: [],
          status: "ok",
          skip_reason: null,
        },
      ],
      price_series: [{ date: "2023-01-01", open: 1, high: 2, low: 1, close: 2, volume: 10 }],
      warning: [],
      features: { llm_enabled: false },
    },
  };
}

async function waitForPollCycle(delay = 700) {
  await act(async () => {
    await new Promise((resolve) => window.setTimeout(resolve, delay));
  });
}

describe("App", () => {
  beforeEach(() => {
    fetchMock.mockReset();
  });

  it("polls backtest jobs and renders progress plus summary", async () => {
    fetchMock.mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/api/stock/search")) {
        return { ok: true, json: async () => [] };
      }
      if (url === "/api/backtest/jobs" && init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({
            job_id: "job-1",
            status: "queued",
            progress: 0,
            completed_instances: 0,
            total_instances: 91,
            message: "排队中",
            created_at: "2026-03-16T18:00:00",
            finished_at: null,
          }),
        };
      }
      if (url === "/api/backtest/jobs/job-1") {
        return { ok: true, json: async () => buildCompletedJob() };
      }
      throw new Error(`unexpected request: ${url}`);
    });

    render(
      <BrowserRouter>
        <App />
      </BrowserRouter>,
    );

    expect(screen.getByText("回测进度")).toBeInTheDocument();
    expect(screen.getByText("排队中")).toBeInTheDocument();

    await waitForPollCycle();

    await waitFor(() => {
      expect(screen.getAllByText("MACD(8, 21, 5)").length).toBeGreaterThan(0);
    });

    expect(screen.getByText(/贵州茅台/)).toBeInTheDocument();
    expect(screen.getByText("已完成 91 / 91")).toBeInTheDocument();
    expect(screen.getByText("100%")).toBeInTheDocument();
    expect(screen.getByText("ChartTabs")).toBeInTheDocument();
  });

  it("keeps last progress and auto-retries after a transient polling failure", async () => {
    let pollCount = 0;
    fetchMock.mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/api/stock/search")) {
        return { ok: true, json: async () => [] };
      }
      if (url === "/api/backtest/jobs" && init?.method === "POST") {
        return {
          ok: true,
          json: async () => ({
            job_id: "job-1",
            status: "running",
            progress: 87,
            completed_instances: 79,
            total_instances: 91,
            message: "正在回测策略：MACD(8,21,5)",
            created_at: "2026-03-16T18:00:00",
            finished_at: null,
          }),
        };
      }
      if (url === "/api/backtest/jobs/job-1") {
        pollCount += 1;
        if (pollCount === 1) {
          throw new TypeError("network down");
        }
        return { ok: true, json: async () => buildCompletedJob() };
      }
      throw new Error(`unexpected request: ${url}`);
    });

    render(
      <BrowserRouter>
        <App />
      </BrowserRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText("已完成 79 / 91")).toBeInTheDocument();
    });
    await waitForPollCycle();
    expect(screen.getByText("连接中断，正在重连")).toBeInTheDocument();
    expect(screen.getByText("最近连续失败 1 次，系统会自动继续查询当前任务。")).toBeInTheDocument();
    expect(screen.getByText("已完成 79 / 91")).toBeInTheDocument();

    await waitForPollCycle(1200);
    await waitFor(() => {
      expect(screen.getByText("已完成 91 / 91")).toBeInTheDocument();
    });
  });

  it("keeps previous result when creating a new job fails", async () => {
    let createCount = 0;
    fetchMock.mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/api/stock/search")) {
        return { ok: true, json: async () => [] };
      }
      if (url === "/api/backtest/jobs" && init?.method === "POST") {
        createCount += 1;
        if (createCount === 1) {
          return {
            ok: true,
            json: async () => ({
              job_id: "job-1",
              status: "completed",
              progress: 100,
              completed_instances: 91,
              total_instances: 91,
              message: "命中缓存",
              created_at: "2026-03-16T18:00:00",
              finished_at: "2026-03-16T18:00:00",
              result: buildCompletedJob().result,
            }),
          };
        }
        throw new TypeError("network down");
      }
      throw new Error(`unexpected request: ${url}`);
    });

    render(
      <BrowserRouter>
        <App />
      </BrowserRouter>,
    );

    await waitFor(() => {
      expect(screen.getByText(/贵州茅台/)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "开始回测" }));

    await waitFor(() => {
      expect(screen.getByText("无法连接后端服务")).toBeInTheDocument();
    });

    expect(screen.getByText(/贵州茅台/)).toBeInTheDocument();
    expect(screen.getByText("策略排行榜")).toBeInTheDocument();
  });
});
