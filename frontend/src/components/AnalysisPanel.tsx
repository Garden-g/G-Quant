interface Props {
  content: string;
  error: string | null;
  loading: boolean;
}

export function AnalysisPanel({ content, error, loading }: Props) {
  return (
    <section className="analysis-panel">
      <div className="analysis-header">
        <div>
          <p className="eyebrow">AI 流式分析</p>
          <h3>DeepSeek 报告</h3>
        </div>
        {loading && <span className="status-chip">Streaming</span>}
      </div>
      {error ? <p className="error-text">{error}</p> : null}
      <article className="analysis-markdown">
        {content || "点击上方“AI 分析”按钮后，这里会按流式逐段输出 Markdown 报告。"}
      </article>
    </section>
  );
}
