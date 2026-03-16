import { useMemo, useState } from "react";
import { formatNumber, formatPercent } from "../lib/format";
import type { RankingItem } from "../types/api";

interface Props {
  rankings: RankingItem[];
  onSelect: (item: RankingItem) => void;
}

type SortKey = "rank" | "composite_score" | "annual_return" | "max_drawdown" | "sharpe_ratio";

export function RankingTable({ rankings, onSelect }: Props) {
  const [search, setSearch] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("composite_score");
  const [descending, setDescending] = useState(true);
  const [page, setPage] = useState(1);
  const pageSize = 10;

  const filtered = useMemo(() => {
    const normalized = search.trim().toLowerCase();
    const rows = rankings.filter((item) => item.instance_name.toLowerCase().includes(normalized));
    return [...rows].sort((left, right) => {
      const leftValue =
        sortKey === "annual_return"
          ? left.metrics.annual_return
          : sortKey === "max_drawdown"
            ? left.metrics.max_drawdown
            : sortKey === "sharpe_ratio"
              ? left.metrics.sharpe_ratio
              : (left[sortKey] ?? 0);
      const rightValue =
        sortKey === "annual_return"
          ? right.metrics.annual_return
          : sortKey === "max_drawdown"
            ? right.metrics.max_drawdown
            : sortKey === "sharpe_ratio"
              ? right.metrics.sharpe_ratio
              : (right[sortKey] ?? 0);
      return descending ? Number(rightValue) - Number(leftValue) : Number(leftValue) - Number(rightValue);
    });
  }, [descending, rankings, search, sortKey]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const pageData = filtered.slice((page - 1) * pageSize, page * pageSize);

  function toggleSort(next: SortKey) {
    if (next === sortKey) {
      setDescending((value) => !value);
      return;
    }
    setSortKey(next);
    setDescending(true);
  }

  return (
    <section className="ranking-panel">
      <div className="ranking-toolbar">
        <h3>策略排行榜</h3>
        <input
          value={search}
          onChange={(event) => {
            setSearch(event.target.value);
            setPage(1);
          }}
          placeholder="搜索策略名称"
        />
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th><button onClick={() => toggleSort("rank")}>#</button></th>
              <th>策略实例</th>
              <th>类型</th>
              <th><button onClick={() => toggleSort("composite_score")}>评分</button></th>
              <th><button onClick={() => toggleSort("annual_return")}>年化</button></th>
              <th><button onClick={() => toggleSort("max_drawdown")}>回撤</button></th>
              <th><button onClick={() => toggleSort("sharpe_ratio")}>夏普</button></th>
              <th>状态</th>
            </tr>
          </thead>
          <tbody>
            {pageData.map((item) => (
              <tr key={item.instance_name} onClick={() => onSelect(item)}>
                <td>{item.rank ?? "--"}</td>
                <td>{item.instance_name}</td>
                <td>{item.category}</td>
                <td>{formatNumber(item.composite_score, 1)}</td>
                <td className={item.metrics.annual_return >= 0 ? "positive" : "negative"}>
                  {formatPercent(item.metrics.annual_return)}
                </td>
                <td className="negative">{formatPercent(item.metrics.max_drawdown)}</td>
                <td>{formatNumber(item.metrics.sharpe_ratio)}</td>
                <td>{item.status === "ok" ? "正常" : item.status === "skipped" ? "跳过" : "失败"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pagination">
        <button disabled={page <= 1} onClick={() => setPage((value) => Math.max(1, value - 1))}>
          上一页
        </button>
        <span>
          第 {page} / {totalPages} 页
        </span>
        <button disabled={page >= totalPages} onClick={() => setPage((value) => Math.min(totalPages, value + 1))}>
          下一页
        </button>
      </div>
    </section>
  );
}

