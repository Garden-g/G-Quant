import { useEffect, useRef } from "react";
import { ColorType, createChart } from "lightweight-charts";
import type { PriceBar, TradeRecord } from "../types/api";

interface Props {
  priceSeries: PriceBar[];
  trades: TradeRecord[];
}

export function CandlestickChart({ priceSeries, trades }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!containerRef.current) {
      return;
    }

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#f5f4ee" },
        textColor: "#1f2530",
      },
      grid: {
        vertLines: { color: "#d9d7ce" },
        horzLines: { color: "#d9d7ce" },
      },
      width: containerRef.current.clientWidth,
      height: 360,
      rightPriceScale: {
        borderColor: "#d9d7ce",
      },
      timeScale: {
        borderColor: "#d9d7ce",
      },
    });

    const series = chart.addCandlestickSeries({
      upColor: "#c0392b",
      downColor: "#2e8b57",
      wickUpColor: "#c0392b",
      wickDownColor: "#2e8b57",
      borderVisible: false,
    });

    series.setData(
      priceSeries.map((bar) => ({
        time: bar.date,
        open: bar.open,
        high: bar.high,
        low: bar.low,
        close: bar.close,
      })),
    );

    series.setMarkers(
      trades.map((trade) => ({
        time: trade.date,
        position: trade.action === "buy" ? "belowBar" : "aboveBar",
        color: trade.action === "buy" ? "#c0392b" : "#2e8b57",
        shape: trade.action === "buy" ? "arrowUp" : "arrowDown",
        text: trade.action === "buy" ? "买" : "卖",
      })),
    );

    chart.timeScale().fitContent();

    const resizeObserver = new ResizeObserver(() => {
      if (containerRef.current) {
        chart.applyOptions({ width: containerRef.current.clientWidth });
      }
    });
    resizeObserver.observe(containerRef.current);

    return () => {
      resizeObserver.disconnect();
      chart.remove();
    };
  }, [priceSeries, trades]);

  return <div className="chart-shell" ref={containerRef} />;
}
