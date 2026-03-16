import { useEffect, useMemo, useRef, useState } from "react";
import { AnalysisPanel } from "./components/AnalysisPanel";
import { ChartTabs } from "./components/ChartTabs";
import { RankingTable } from "./components/RankingTable";
import { SearchPanel } from "./components/SearchPanel";
import { StrategyDetail } from "./components/StrategyDetail";
import { SummaryPanel } from "./components/SummaryPanel";
import { createAnalysisEventSource, createBacktestJob, fetchBacktestJob, fetchSearch } from "./lib/api";
import type {
  BacktestJobStatus,
  BacktestResponse,
  BacktestUiState,
  RankingItem,
  StockSearchItem,
} from "./types/api";

const BACKTEST_POLL_INTERVAL_MS = 500;
const BACKTEST_RETRY_DELAYS_MS = [1000, 2000, 4000];
const MAX_POLL_FAILURES = 3;

interface StableProgressSnapshot {
  progress: number;
  completed: number;
  total: number;
  message: string;
}

export default function App() {
  const [stockInput, setStockInput] = useState("600519");
  const [years, setYears] = useState(3);
  const [settlementMode, setSettlementMode] = useState("T+1");
  const [suggestions, setSuggestions] = useState<StockSearchItem[]>([]);
  const [data, setData] = useState<BacktestResponse | null>(null);
  const [selectedStrategy, setSelectedStrategy] = useState<RankingItem | null>(null);
  const [analysisContent, setAnalysisContent] = useState("");
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [backtestState, setBacktestState] = useState<BacktestUiState>("idle");
  const [progressPercent, setProgressPercent] = useState(0);
  const [completedInstances, setCompletedInstances] = useState(0);
  const [totalInstances, setTotalInstances] = useState(0);
  const [progressMessage, setProgressMessage] = useState("点击开始回测后会显示实时进度。");
  const [progressError, setProgressError] = useState<string | null>(null);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [pollFailureCount, setPollFailureCount] = useState(0);
  const [, setLastStableProgress] = useState<StableProgressSnapshot>({
    progress: 0,
    completed: 0,
    total: 0,
    message: "点击开始回测后会显示实时进度。",
  });
  const eventSourceRef = useRef<EventSource | null>(null);
  const pollTimerRef = useRef<number | null>(null);
  const activeJobIdRef = useRef<string | null>(null);
  const pollPendingRef = useRef(false);
  const pollFailureCountRef = useRef(0);
  const lastStableProgressRef = useRef<StableProgressSnapshot>({
    progress: 0,
    completed: 0,
    total: 0,
    message: "点击开始回测后会显示实时进度。",
  });

  const loading =
    backtestState === "queued" || backtestState === "running" || backtestState === "reconnecting";
  const canResume = Boolean(activeJobId && (backtestState === "failed" || backtestState === "reconnecting"));

  useEffect(() => {
    if (stockInput.trim().length < 2) {
      setSuggestions([]);
      return;
    }
    const timer = window.setTimeout(async () => {
      try {
        const result = await fetchSearch(stockInput);
        setSuggestions(result);
      } catch {
        setSuggestions([]);
      }
    }, 250);
    return () => window.clearTimeout(timer);
  }, [stockInput]);

  useEffect(() => {
    void handleBacktest();
    return () => {
      stopBacktestPolling();
      eventSourceRef.current?.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const topStrategy = useMemo(
    () => selectedStrategy ?? data?.rankings.find((item) => item.rank === 1) ?? null,
    [data?.rankings, selectedStrategy],
  );

  function stopBacktestPolling() {
    if (pollTimerRef.current !== null) {
      window.clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
    pollPendingRef.current = false;
  }

  function resetPollFailures() {
    pollFailureCountRef.current = 0;
    setPollFailureCount(0);
  }

  function markActiveJob(jobId: string | null) {
    activeJobIdRef.current = jobId;
    setActiveJobId(jobId);
  }

  function applyProgressSnapshot(snapshot: StableProgressSnapshot) {
    setProgressPercent(snapshot.progress);
    setCompletedInstances(snapshot.completed);
    setTotalInstances(snapshot.total);
    setProgressMessage(snapshot.message);
  }

  function rememberStableProgress(job: BacktestJobStatus) {
    const snapshot = {
      progress: job.progress ?? 0,
      completed: job.completed_instances ?? 0,
      total: job.total_instances ?? 0,
      message: job.message || "正在等待任务状态更新。",
    };
    lastStableProgressRef.current = snapshot;
    setLastStableProgress(snapshot);
    applyProgressSnapshot(snapshot);
  }

  function applyCompletedResult(result: BacktestResponse | null | undefined) {
    if (!result) {
      setProgressError("回测任务已完成，但没有返回结果。");
      setBacktestState("failed");
      return;
    }
    setData(result);
    setSelectedStrategy(result.rankings.find((item) => item.rank === 1) ?? result.rankings[0] ?? null);
  }

  function syncBacktestJob(job: BacktestJobStatus) {
    markActiveJob(job.job_id);
    resetPollFailures();
    setProgressError(null);

    if (job.status === "failed") {
      setBacktestState("failed");
      rememberStableProgress(job);
      setProgressError(job.error ?? job.message ?? "回测失败");
      stopBacktestPolling();
      return;
    }

    if (job.status === "completed") {
      setBacktestState("completed");
      rememberStableProgress(job);
      applyCompletedResult(job.result);
      stopBacktestPolling();
      return;
    }

    setBacktestState(job.status);
    rememberStableProgress(job);
  }

  function failBacktest(message: string, options?: { keepJobId?: boolean }) {
    stopBacktestPolling();
    setBacktestState("failed");
    setProgressMessage(lastStableProgressRef.current.message || "回测失败");
    setProgressError(message);
    if (!options?.keepJobId) {
      markActiveJob(null);
    }
  }

  function scheduleBacktestPoll(jobId: string, delayMs: number) {
    stopBacktestPolling();
    pollTimerRef.current = window.setTimeout(() => {
      void pollBacktestJob(jobId);
    }, delayMs);
  }

  async function pollBacktestJob(jobId: string) {
    if (pollPendingRef.current || activeJobIdRef.current !== jobId) {
      return;
    }

    pollPendingRef.current = true;
    try {
      const job = await fetchBacktestJob(jobId);
      if (activeJobIdRef.current !== jobId) {
        return;
      }
      syncBacktestJob(job);
      if (job.status === "queued" || job.status === "running") {
        scheduleBacktestPoll(jobId, BACKTEST_POLL_INTERVAL_MS);
      }
    } catch (error) {
      if (activeJobIdRef.current !== jobId) {
        return;
      }

      const message = error instanceof Error ? error.message : "读取回测任务失败";
      if (message === "上一个回测任务已失效") {
        failBacktest(message);
        return;
      }

      const nextFailureCount = pollFailureCountRef.current + 1;
      pollFailureCountRef.current = nextFailureCount;
      setPollFailureCount(nextFailureCount);

      if (nextFailureCount >= MAX_POLL_FAILURES) {
        failBacktest(message, { keepJobId: true });
        return;
      }

      setBacktestState("reconnecting");
      applyProgressSnapshot(lastStableProgressRef.current);
      setProgressError(null);
      setProgressMessage(`连接中断，正在重连（第 ${nextFailureCount} 次）`);
      const retryDelay =
        BACKTEST_RETRY_DELAYS_MS[nextFailureCount - 1] ??
        BACKTEST_RETRY_DELAYS_MS[BACKTEST_RETRY_DELAYS_MS.length - 1] ??
        4000;
      scheduleBacktestPoll(jobId, retryDelay);
    } finally {
      pollPendingRef.current = false;
    }
  }

  async function resumeExistingJob(jobId: string): Promise<boolean> {
    try {
      const job = await fetchBacktestJob(jobId);
      if (job.status === "failed") {
        markActiveJob(null);
        return false;
      }
      syncBacktestJob(job);
      if (job.status === "queued" || job.status === "running") {
        scheduleBacktestPoll(jobId, BACKTEST_POLL_INTERVAL_MS);
      }
      return true;
    } catch (error) {
      const message = error instanceof Error ? error.message : "读取回测任务失败";
      if (message === "上一个回测任务已失效") {
        markActiveJob(null);
        return false;
      }
      failBacktest(message, { keepJobId: true });
      return true;
    }
  }

  async function handleBacktest() {
    stopBacktestPolling();
    eventSourceRef.current?.close();
    setAnalysisLoading(false);
    setAnalysisContent("");
    setAnalysisError(null);

    if (activeJobIdRef.current && backtestState !== "completed") {
      setProgressError(null);
      setProgressMessage("正在查询上一个任务");
      const resumed = await resumeExistingJob(activeJobIdRef.current);
      if (resumed) {
        return;
      }
    }

    resetPollFailures();
    setBacktestState("queued");
    setProgressPercent(0);
    setCompletedInstances(0);
    setTotalInstances(0);
    setProgressMessage("正在创建回测任务");
    setProgressError(null);

    try {
      const job = await createBacktestJob(stockInput, years, settlementMode);
      syncBacktestJob(job);
      if (job.status === "queued" || job.status === "running") {
        scheduleBacktestPoll(job.job_id, BACKTEST_POLL_INTERVAL_MS);
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "创建回测任务失败";
      setBacktestState("failed");
      setProgressMessage(activeJobIdRef.current ? "无法创建新任务，可继续查询上一个任务" : "回测失败");
      setProgressError(message);
      if (!activeJobIdRef.current) {
        setProgressPercent(0);
        setCompletedInstances(0);
        setTotalInstances(0);
      }
    }
  }

  function handleStartAnalysis() {
    if (!data) {
      return;
    }
    eventSourceRef.current?.close();
    setAnalysisContent("");
    setAnalysisError(null);
    setAnalysisLoading(true);
    const source = createAnalysisEventSource(stockInput, years, settlementMode);
    eventSourceRef.current = source;
    source.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data) as { type: string; content: string };
        if (payload.type === "chunk") {
          setAnalysisContent((current) => current + payload.content);
        } else if (payload.type === "done") {
          setAnalysisLoading(false);
          source.close();
        } else if (payload.type === "error") {
          setAnalysisError(payload.content);
          setAnalysisLoading(false);
          source.close();
        }
      } catch {
        setAnalysisError("AI 返回格式无法解析");
        setAnalysisLoading(false);
        source.close();
      }
    };
    source.onerror = () => {
      setAnalysisError("AI 分析流已中断");
      setAnalysisLoading(false);
      source.close();
    };
  }

  return (
    <main className="page-shell">
      <SearchPanel
        stockInput={stockInput}
        years={years}
        settlementMode={settlementMode}
        suggestions={suggestions}
        loading={loading}
        progressState={backtestState}
        progressPercent={progressPercent}
        completedInstances={completedInstances}
        totalInstances={totalInstances}
        progressMessage={progressMessage}
        progressError={progressError}
        pollFailureCount={pollFailureCount}
        canResume={canResume}
        onStockInputChange={setStockInput}
        onYearsChange={setYears}
        onSettlementChange={setSettlementMode}
        onSuggestionPick={(item) => {
          setStockInput(item.ts_code);
          setSuggestions([]);
        }}
        onSubmit={() => {
          void handleBacktest();
        }}
        onResume={() => {
          if (activeJobIdRef.current) {
            void resumeExistingJob(activeJobIdRef.current);
          }
        }}
      />

      {data ? (
        <>
          <SummaryPanel
            data={data}
            onAnalyze={handleStartAnalysis}
            analysisDisabled={!data.features?.llm_enabled}
            analysisLoading={analysisLoading}
          />
          <ChartTabs rankings={data.rankings} selectedStrategy={topStrategy} priceSeries={data.price_series} />
          <div className="main-grid">
            <RankingTable rankings={data.rankings} onSelect={setSelectedStrategy} />
            <StrategyDetail item={selectedStrategy} />
          </div>
          <AnalysisPanel content={analysisContent} error={analysisError} loading={analysisLoading} />
        </>
      ) : (
        <section className="empty-panel">
          <p>输入股票并开始回测，这里会展示排行榜、图表和 AI 分析结果。</p>
        </section>
      )}

      <footer className="site-footer">
        本平台仅供学习研究，不构成投资建议。历史回测不代表未来收益，投资有风险，入市需谨慎。
      </footer>
    </main>
  );
}
