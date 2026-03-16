import {
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  Tooltip,
} from "chart.js";
import { Line } from "react-chartjs-2";
import type { RankingItem } from "../types/api";

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Legend);

interface Props {
  rankings: RankingItem[];
}

export function NetValueChart({ rankings }: Props) {
  const top = rankings.filter((item) => item.status === "ok").slice(0, 10);
  const labels = top[0]?.equity_curve.map((point) => point.date) ?? [];
  const palette = [
    "oklch(0.2 0.02 250)",
    "oklch(0.35 0.02 250)",
    "oklch(0.45 0.02 250)",
    "oklch(0.55 0.02 250)",
    "oklch(0.62 0.02 250)",
  ];

  return (
    <Line
      data={{
        labels,
        datasets: top.map((item, index) => ({
          label: item.instance_name,
          data: item.equity_curve.map((point) => point.value),
          borderColor: palette[index] ?? "oklch(0.72 0.02 250)",
          borderWidth: index === 0 ? 3 : 1.5,
          pointRadius: 0,
        })),
      }}
      options={{
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { position: "bottom" },
        },
      }}
    />
  );
}

