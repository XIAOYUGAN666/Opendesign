import { useEffect, useMemo, useState } from "react";
import { Database, FileSearch, Loader2, Plus, RefreshCw } from "lucide-react";

import {
  fetchIndexJobs,
  fetchKnowledgeStatus,
  fetchKnowledgeSources,
  importKnowledgeSources,
  rebuildKnowledgeIndex,
  scanKnowledgeSources,
  type IndexJob,
  type KnowledgeStatus,
  type KnowledgeSource,
} from "../api";

type KnowledgeLoadState = {
  sources: KnowledgeSource[];
  indexJobs: IndexJob[];
  status: KnowledgeStatus | null;
};

const EMPTY_STATE: KnowledgeLoadState = {
  sources: [],
  indexJobs: [],
  status: null,
};

function formatPercent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

function sourceTypeLabel(type: string): string {
  return type === "pdf" ? "PDF" : type.toUpperCase();
}

function sourceStatusLabel(source: KnowledgeSource): string {
  if (!source.enabled) {
    return "已停用";
  }
  return source.error ? "异常" : source.status;
}

function sourceStatusClass(source: KnowledgeSource): string {
  if (!source.enabled) {
    return "is-muted";
  }
  if (source.error) {
    return "is-danger";
  }
  if (source.status === "indexed" || source.last_indexed_at) {
    return "is-ready";
  }
  return "is-running";
}

function sourceChunkCount(source: KnowledgeSource): string {
  const value =
    (source as { chunks_count?: unknown; chunk_count?: unknown; chunks?: unknown }).chunks_count ??
    (source as { chunks_count?: unknown; chunk_count?: unknown; chunks?: unknown }).chunk_count ??
    (source as { chunks_count?: unknown; chunk_count?: unknown; chunks?: unknown }).chunks;
  return typeof value === "number" ? String(value) : "-";
}

function formatDateTime(value?: string | null): string {
  if (!value) {
    return "-";
  }
  return new Intl.DateTimeFormat(undefined, {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function mergeSources(current: KnowledgeSource[], incoming: KnowledgeSource[]): KnowledgeSource[] {
  const byId = new Map(current.map((source) => [source.id, source]));
  for (const source of incoming) {
    byId.set(source.id, source);
  }
  return Array.from(byId.values()).sort((left, right) =>
    `${left.type}-${left.category}-${left.title}`.localeCompare(`${right.type}-${right.category}-${right.title}`),
  );
}

function AdminEmpty({ children }: { children: string }) {
  return <div className="admin-empty">{children}</div>;
}

export default function KnowledgeAdminPage() {
  const [state, setState] = useState<KnowledgeLoadState>(EMPTY_STATE);
  const [isLoading, setIsLoading] = useState(true);
  const [isScanning, setIsScanning] = useState(false);
  const [isImportingSources, setIsImportingSources] = useState(false);
  const [isRebuilding, setIsRebuilding] = useState(false);
  const [error, setError] = useState("");
  const [statusWarning, setStatusWarning] = useState("");
  const [actionMessage, setActionMessage] = useState("");
  const [scanRoot, setScanRoot] = useState("");
  const [sourceInput, setSourceInput] = useState("");
  const [sourceCategory, setSourceCategory] = useState("用户提供");

  async function refreshKnowledgeStatus(): Promise<void> {
    try {
      const status = await fetchKnowledgeStatus();
      setState((current) => ({ ...current, status }));
      setStatusWarning("");
    } catch {
      setState((current) => ({ ...current, status: null }));
      setStatusWarning("索引状态暂时不可用");
    }
  }

  async function loadKnowledgeData(): Promise<void> {
    setIsLoading(true);
    setError("");
    setStatusWarning("");
    try {
      const [sourcesResult, indexJobsResult, statusResult] = await Promise.allSettled([
        fetchKnowledgeSources(),
        fetchIndexJobs(),
        fetchKnowledgeStatus(),
      ]);

      setState({
        sources: sourcesResult.status === "fulfilled" ? sourcesResult.value : [],
        indexJobs: indexJobsResult.status === "fulfilled" ? indexJobsResult.value : [],
        status: statusResult.status === "fulfilled" ? statusResult.value : null,
      });

      if (statusResult.status === "rejected") {
        setStatusWarning("索引状态暂时不可用");
      }

      if (sourcesResult.status === "rejected" || indexJobsResult.status === "rejected") {
        let failure: unknown;
        if (sourcesResult.status === "rejected") {
          failure = sourcesResult.reason;
        } else if (indexJobsResult.status === "rejected") {
          failure = indexJobsResult.reason;
        }
        const message = failure instanceof Error ? failure.message : "知识库数据加载失败";
        setError(message);
      }
    } catch (loadError) {
      const message = loadError instanceof Error ? loadError.message : "知识库数据加载失败";
      setError(message);
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    void loadKnowledgeData();
  }, []);

  const sourceSummary = useMemo(() => {
    const pdf = state.sources.filter((source) => source.type === "pdf").length;
    const url = state.sources.filter((source) => source.type === "url").length;
    const failed = state.sources.filter((source) => source.error).length;
    return { pdf, url, failed };
  }, [state.sources]);

  async function onScanSources(): Promise<void> {
    setIsScanning(true);
    setError("");
    setActionMessage("");
    try {
      const result = await scanKnowledgeSources();
      setState((current) => ({ ...current, sources: result.items }));
      setScanRoot(result.root);
      setActionMessage(`扫描完成：${result.summary.pdf} PDF / ${result.summary.url} URL`);
      await refreshKnowledgeStatus();
    } catch (scanError) {
      const message = scanError instanceof Error ? scanError.message : "扫描来源失败";
      setError(message);
    } finally {
      setIsScanning(false);
    }
  }

  async function onImportSources(): Promise<void> {
    const sources = sourceInput
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
    if (sources.length === 0) {
      setError("请输入资料来源");
      return;
    }

    setIsImportingSources(true);
    setError("");
    setActionMessage("");
    try {
      const result = await importKnowledgeSources(sources, sourceCategory);
      setState((current) => ({ ...current, sources: mergeSources(current.sources, result.items) }));
      setSourceInput("");
      setActionMessage(`已添加：${result.summary.pdf} PDF / ${result.summary.url} URL`);
      await refreshKnowledgeStatus();
    } catch (importError) {
      const message = importError instanceof Error ? importError.message : "添加来源失败";
      setError(message);
    } finally {
      setIsImportingSources(false);
    }
  }

  async function onRebuildIndex(): Promise<void> {
    setIsRebuilding(true);
    setError("");
    setActionMessage("");
    try {
      const job = await rebuildKnowledgeIndex();
      setState((current) => ({
        ...current,
        indexJobs: [job, ...current.indexJobs],
        status: current.status
          ? {
              ...current.status,
              status: "indexing",
              latest_job: job,
            }
          : current.status,
      }));
      setActionMessage(`索引任务已提交：${job.id}`);
      await refreshKnowledgeStatus();
    } catch (rebuildError) {
      const message = rebuildError instanceof Error ? rebuildError.message : "重建索引失败";
      setError(message);
    } finally {
      setIsRebuilding(false);
    }
  }

  return (
    <section className="admin-dashboard-page" data-testid="admin-knowledge-page">
      <header className="admin-dashboard-header">
        <div>
          <h2>知识库</h2>
          <p>管理用户提供的 Dlubal PDF / URL 来源，以及 LangChain RAG 索引任务。</p>
        </div>
        <div className="admin-header-actions">
          <button type="button" className="admin-secondary-button" onClick={() => void loadKnowledgeData()}>
            <RefreshCw size={15} className={isLoading ? "admin-spin" : ""} />
            <span>刷新</span>
          </button>
        </div>
      </header>

      {error ? <div className="admin-error">{error}</div> : null}
      {statusWarning ? <div className="admin-error">{statusWarning}</div> : null}
      {actionMessage ? <div className="admin-success">{actionMessage}</div> : null}

      <div className="admin-summary-grid">
        <article className="admin-summary-item">
          <FileSearch size={18} />
          <div>
            <span>知识来源</span>
            <strong>
              {sourceSummary.pdf} PDF / {sourceSummary.url} URL
            </strong>
          </div>
        </article>
        <article className="admin-summary-item">
          <Database size={18} />
          <div>
            <span>索引状态</span>
            <strong>
              {state.status ? `${state.status.status} / ${state.status.chunk_count} chunks` : "未知"}
            </strong>
          </div>
        </article>
        <article className="admin-summary-item">
          <Database size={18} />
          <div>
            <span>索引任务</span>
            <strong>{state.indexJobs[0]?.status ?? "无任务"}</strong>
          </div>
        </article>
        <article className="admin-summary-item">
          <RefreshCw size={18} />
          <div>
            <span>最近索引</span>
            <strong>{formatDateTime(state.indexJobs[0]?.finished_at ?? state.indexJobs[0]?.started_at)}</strong>
          </div>
        </article>
        <article className="admin-summary-item">
          <Database size={18} />
          <div>
            <span>异常来源</span>
            <strong>{sourceSummary.failed}</strong>
          </div>
        </article>
      </div>

      <div className="admin-workbench-grid">
        <section className="admin-section admin-section-wide">
          <header className="admin-section-header">
            <div>
              <h3>知识来源</h3>
              <p>{scanRoot || "用户提供 PDF / URL 来源清单"}</p>
            </div>
            <button
              type="button"
              className="admin-secondary-button"
              onClick={() => void onScanSources()}
              disabled={isScanning}
            >
              {isScanning ? <Loader2 size={15} className="admin-spin" /> : <FileSearch size={15} />}
              <span>扫描来源</span>
            </button>
          </header>

          <div className="admin-source-form">
            <label>
              <span>资料来源</span>
              <textarea
                value={sourceInput}
                onChange={(event) => setSourceInput(event.target.value)}
                rows={3}
                placeholder="每行一个 PDF 路径、文件夹、URL 或 .txt 链接清单"
              />
            </label>
            <label>
              <span>分类</span>
              <input
                value={sourceCategory}
                onChange={(event) => setSourceCategory(event.target.value)}
                placeholder="用户提供"
              />
            </label>
            <button
              type="button"
              className="admin-primary-button"
              onClick={() => void onImportSources()}
              disabled={isImportingSources}
            >
              {isImportingSources ? <Loader2 size={15} className="admin-spin" /> : <Plus size={15} />}
              <span>添加来源</span>
            </button>
          </div>

          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>类型</th>
                  <th>标题</th>
                  <th>分类</th>
                  <th>状态</th>
                  <th>Chunks</th>
                  <th>Updated</th>
                  <th>路径 / URL</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {state.sources.map((source) => (
                  <tr key={source.id}>
                    <td>{sourceTypeLabel(source.type)}</td>
                    <td>{source.title}</td>
                    <td>{source.category}</td>
                    <td>
                      <span className={`status-badge ${sourceStatusClass(source)}`}>{sourceStatusLabel(source)}</span>
                    </td>
                    <td>{sourceChunkCount(source)}</td>
                    <td>{formatDateTime(source.last_indexed_at)}</td>
                    <td className="admin-path-cell">{source.path_or_url}</td>
                    <td>
                      <button type="button" className="admin-table-action" title={`查看 ${source.title}`}>
                        查看
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {state.sources.length === 0 ? (
              <AdminEmpty>{isLoading ? "正在加载来源" : "暂无知识来源，请先添加或扫描"}</AdminEmpty>
            ) : null}
          </div>
        </section>

        <section className="admin-section admin-section-wide">
          <header className="admin-section-header">
            <div>
              <h3>索引任务</h3>
              <p>Chroma / Embedding</p>
            </div>
            <button
              type="button"
              className="admin-primary-button"
              onClick={() => void onRebuildIndex()}
              disabled={isRebuilding}
            >
              {isRebuilding ? <Loader2 size={15} className="admin-spin" /> : <Database size={15} />}
              <span>重建索引</span>
            </button>
          </header>
          <div className="admin-list">
            {state.indexJobs.map((job) => (
              <div className="admin-list-row" key={job.id}>
                <div>
                  <strong>{job.id}</strong>
                  <span>{job.mode}</span>
                </div>
                <div>
                  <strong>
                    <span className={`status-badge ${job.status === "completed" ? "is-ready" : "is-running"}`}>
                      {job.status}
                    </span>
                  </strong>
                  <span>{formatPercent(job.progress)}</span>
                </div>
              </div>
            ))}
            {state.indexJobs.length === 0 ? (
              <AdminEmpty>{isLoading ? "正在加载任务" : "暂无索引任务"}</AdminEmpty>
            ) : null}
          </div>
        </section>
      </div>
    </section>
  );
}
