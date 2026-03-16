import {
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LineElement,
  LinearScale,
  PointElement,
  Tooltip,
} from "chart.js";
import { Line } from "react-chartjs-2";
import type { RankingItem } from "../types/api";

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Legend, Filler);

interface Props {
  strategy?: RankingItem | null;
}

export function DrawdownChart({ strategy }: Props) {
  const labels = strategy?.drawdown_curve.map((point) => point.date) ?? [];
  const values = strategy?.drawdown_curve.map((point) => point.value) ?? [];

  return (
    <Line
      data={{
        labels,
        datasets: [
          {
            label: strategy?.instance_name ?? "回撤",
            data: values,
            borderColor: "oklch(0.52 0.14 145)",
            backgroundColor: "color-mix(in oklab, oklch(0.52 0.14 145) 28%, transparent)",
            pointRadius: 0,
            fill: true,
          },
        ],
      }}
      options={{
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: {
            ticks: {
              callback: (value) => `${(Number(value) * 100).toFixed(0)}%`,
            },
          },
        },
      }}
    />
  );
}

