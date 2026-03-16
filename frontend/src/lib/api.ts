import type {
  BacktestJobStatus,
  BacktestResponse,
  DataSyncJobStatus,
  StockSearchItem,
} from "../types/api";

const DEFAULT_TIMEOUT_MS = 10_000;

class ApiRequestError extends Error {
  status?: number;
  kind: "network" | "timeout" | "http";

  constructor(message: string, kind: "network" | "timeout" | "http", status?: number) {
    super(message);
    this.name = "ApiRequestError";
    this.kind = kind;
    this.status = status;
  }
}

async function fetchJson<T>(input: string, init?: RequestInit, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(input, {
      ...init,
      signal: controller.signal,
    });
    if (!response.ok) {
      const payload = (await response.json().catch(() => null)) as { detail?: string } | null;
      throw new ApiRequestError(payload?.detail ?? `请求失败 (${response.status})`, "http", response.status);
    }
    return response.json() as Promise<T>;
  } catch (error) {
    if (error instanceof ApiRequestError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiRequestError("请求超时", "timeout");
    }
    throw new ApiRequestError("网络连接失败", "network");
  } finally {
    window.clearTimeout(timer);
  }
}

function mapCreateBacktestError(error: unknown): Error {
  if (error instanceof ApiRequestError) {
    if (error.kind === "network") {
      return new Error("无法连接后端服务");
    }
    if (error.kind === "timeout") {
      return new Error("创建回测任务超时，请稍后重试");
    }
    return new Error(error.message);
  }
  return new Error("创建回测任务失败");
}

function mapPollBacktestError(error: unknown): Error {
  if (error instanceof ApiRequestError) {
    if (error.kind === "network") {
      return new Error("连接后端服务失败");
    }
    if (error.kind === "timeout") {
      return new Error("查询任务状态超时");
    }
    if (error.status === 404) {
      return new Error("上一个回测任务已失效");
    }
    return new Error(error.message);
  }
  return new Error("读取回测任务失败");
}

export async function fetchSearch(q: string): Promise<StockSearchItem[]> {
  return fetchJson<StockSearchItem[]>(`/api/stock/search?q=${encodeURIComponent(q)}`);
}

export async function fetchBacktest(
  stock: string,
  years: number,
  settlementMode: string,
): Promise<BacktestResponse> {
  const search = new URLSearchParams({
    stock,
    years: String(years),
    settlement_mode: settlementMode,
  });
  return fetchJson<BacktestResponse>(`/api/backtest?${search.toString()}`);
}

export async function createBacktestJob(
  stock: string,
  years: number,
  settlementMode: string,
): Promise<BacktestJobStatus> {
  try {
    return await fetchJson<BacktestJobStatus>(
      "/api/backtest/jobs",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          stock,
          years,
          settlement_mode: settlementMode,
        }),
      },
      DEFAULT_TIMEOUT_MS,
    );
  } catch (error) {
    throw mapCreateBacktestError(error);
  }
}

export async function fetchBacktestJob(jobId: string): Promise<BacktestJobStatus> {
  try {
    return await fetchJson<BacktestJobStatus>(`/api/backtest/jobs/${encodeURIComponent(jobId)}`, undefined, 8_000);
  } catch (error) {
    throw mapPollBacktestError(error);
  }
}

export async function createDataSyncJob(scope = "all_market"): Promise<DataSyncJobStatus> {
  const response = await fetch("/api/data-sync/jobs", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ scope }),
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(payload?.detail ?? "创建数据同步任务失败");
  }
  return response.json();
}

export async function fetchDataSyncJob(jobId: string): Promise<DataSyncJobStatus> {
  const response = await fetch(`/api/data-sync/jobs/${encodeURIComponent(jobId)}`);
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as { detail?: string } | null;
    throw new Error(payload?.detail ?? "读取数据同步任务失败");
  }
  return response.json();
}

export function createAnalysisEventSource(stock: string, years: number, settlementMode: string): EventSource {
  const search = new URLSearchParams({
    stock,
    years: String(years),
    settlement_mode: settlementMode,
  });
  return new EventSource(`/api/analysis?${search.toString()}`);
}
