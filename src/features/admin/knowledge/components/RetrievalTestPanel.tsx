import { Play, Search } from "lucide-react";
import { useState } from "react";

import { runRetrievalTest } from "../api";
import type { KnowledgeSource, RetrievalHit } from "../types";

type RetrievalTestPanelProps = {
  sources: KnowledgeSource[];
};

export function RetrievalTestPanel({ sources }: RetrievalTestPanelProps) {
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<RetrievalHit[]>([]);
  const [isRunning, setIsRunning] = useState(false);

  async function run(): Promise<void> {
    if (!query.trim()) {
      return;
    }
    setIsRunning(true);
    try {
      const result = await runRetrievalTest({ query: query.trim() });
      setHits(result.hits);
    } finally {
      setIsRunning(false);
    }
  }

  return (
    <section className="knowledge-side-panel">
      <header className="knowledge-panel-header">
        <div>
          <h3>检索测试</h3>
          <p>确认解析后的内容是否能被召回。</p>
        </div>
        <Search size={17} />
      </header>
      <label className="knowledge-field">
        <span>查询</span>
        <textarea value={query} onChange={(event) => setQuery(event.target.value)} placeholder="输入测试问题" />
      </label>
      <button type="button" className="knowledge-primary-button" onClick={() => void run()} disabled={isRunning}>
        <Play size={15} />
        运行
      </button>
      <div className="knowledge-hit-list">
        {hits.map((hit) => (
          <article key={hit.chunk_id}>
            <strong>{hit.citation}</strong>
            <p>{hit.content}</p>
            <span>{Math.round(hit.combined_score * 100)}%</span>
          </article>
        ))}
        {hits.length === 0 ? <div className="knowledge-empty">尚未运行测试，结果会显示在这里</div> : null}
      </div>
      <small className="knowledge-muted">当前来源：{sources.length} 个</small>
    </section>
  );
}
