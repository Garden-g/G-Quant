import {
  Chart as ChartJS,
  Filler,
  Legend,
  LineElement,
  PointElement,
  RadialLinearScale,
  Tooltip,
} from "chart.js";
import { Radar } from "react-chartjs-2";
import type { RankingItem } from "../types/api";

ChartJS.register(RadialLinearScale, PointElement, LineElement, Filler, Tooltip, Legend);

interface Props {
  rankings: RankingItem[];
}

export function RadarMetricsChart({ rankings }: Props) {
  const top = rankings.filter((item) => item.status === "ok").slice(0, 5);
  const labels = ["年化收益", "夏普", "回撤控制", "胜率", "盈亏比", "Calmar"];
  return (
    <Radar
      data={{
        labels,
        datasets: top.map((item, index) => ({
          label: item.instance_name,
          data: [
            item.metrics.annual_return * 100,
            item.metrics.sharpe_ratio * 20,
            Math.max(0, 100 - Math.abs(item.metrics.max_drawdown * 100)),
            item.metrics.win_rate * 100,
            item.metrics.profit_loss_ratio * 20,
            item.metrics.calmar_ratio * 20,
          ],
          borderColor: `oklch(${0.25 + index * 0.1} 0.02 250)`,
          backgroundColor: `color-mix(in oklab, oklch(${0.25 + index * 0.1} 0.02 250) 18%, transparent)`,
        })),
      }}
      options={{
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          r: {
            suggestedMin: 0,
            suggestedMax: 100,
          },
        },
      }}
    />
  );
}

