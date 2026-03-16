import { useMemo, useState } from "react";
import { CandlestickChart } from "../charts/CandlestickChart";
import { DrawdownChart } from "../charts/DrawdownChart";
import { NetValueChart } from "../charts/NetValueChart";
import { RadarMetricsChart } from "../charts/RadarMetricsChart";
import type { PriceBar, RankingItem } from "../types/api";

type TabKey = "equity" | "drawdown" | "candles" | "radar";

interface Props {
  rankings: RankingItem[];
  selectedStrategy?: RankingItem | null;
  priceSeries: PriceBar[];
}

export function ChartTabs({ rankings, selectedStrategy, priceSeries }: Props) {
  const [tab, setTab] = useState<TabKey>("equity");
  const selected = useMemo(
    () => selectedStrategy ?? rankings.find((item) => item.rank === 1),
    [rankings, selectedStrategy],
  );

  return (
    <section className="chart-panel">
      <div className="tab-header">
        {[
          ["equity", "净值曲线"],
          ["drawdown", "回撤曲线"],
          ["candles", "K 线 + 买卖点"],
          ["radar", "指标雷达图"],
        ].map(([key, label]) => (
          <button
            key={key}
            className={tab === key ? "tab active" : "tab"}
            onClick={() => setTab(key as TabKey)}
          >
            {label}
          </button>
        ))}
      </div>
      <div className="chart-area">
        {tab === "equity" && <NetValueChart rankings={rankings} />}
        {tab === "drawdown" && <DrawdownChart strategy={selected} />}
        {tab === "candles" && <CandlestickChart priceSeries={priceSeries} trades={selected?.trades ?? []} />}
        {tab === "radar" && <RadarMetricsChart rankings={rankings} />}
      </div>
    </section>
  );
}
