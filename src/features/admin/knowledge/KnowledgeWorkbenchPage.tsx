import { RefreshCw } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import {
  deleteKnowledgeSource,
  fetchKnowledgeConfig,
  fetchKnowledgeJobs,
  fetchKnowledgeLogs,
  fetchKnowledgeSources,
  parseKnowledgeSource,
} from "./api";
import { DirectorySourcePanel } from "./components/DirectorySourcePanel";
import { FileSourcePanel } from "./components/FileSourcePanel";
import { KnowledgeConfigPanel } from "./components/KnowledgeConfigPanel";
import { KnowledgeLogsPanel } from "./components/KnowledgeLogsPanel";
import { RetrievalTestPanel } from "./components/RetrievalTestPanel";
import { SourceTabs } from "./components/SourceTabs";
import { UrlSourcePanel } from "./components/UrlSourcePanel";
import type { KnowledgeConfig, KnowledgeJob, KnowledgeSource, SourceType } from "./types";

export default function KnowledgeWorkbenchPage() {
  const [sources, setSources] = useState<KnowledgeSource[]>([]);
  const [jobs, setJobs] = useState<KnowledgeJob[]>([]);
  const [config, setConfig] = useState<KnowledgeConfig | null>(null);
  const [activeTab, setActiveTab] = useState<SourceType>("file");
  const [parseNow, setParseNow] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  const [message, setMessage] = useState("");

  async function loadData(): Promise<void> {
    setIsLoading(true);
    setMessage("");
    const [sourceResult, jobResult, logResult, configResult] = await Promise.allSettled([
      fetchKnowledgeSources(),
      fetchKnowledgeJobs(),
      fetchKnowledgeLogs(),
      fetchKnowledgeConfig(),
    ]);
    if (sourceResult.status === "fulfilled") {
      setSources(sourceResult.value);
    }
    if (jobResult.status === "fulfilled") {
      setJobs(jobResult.value);
    } else if (logResult.status === "fulfilled") {
      setJobs(logResult.value);
    }
    if (configResult.status === "fulfilled") {
      setConfig(configResult.value);
    }
    if (sourceResult.status === "rejected") {
      setMessage("知识库来源加载失败");
    }
    setIsLoading(false);
  }

  useEffect(() => {
    void loadData();
  }, []);

  const counts = useMemo(
    () => ({
      file: sources.filter((source) => source.source_type === "file").length,
      directory: sources.filter((source) => source.source_type === "directory").length,
      url: sources.filter((source) => source.source_type === "url").length,
    }),
    [sources],
  );
  const filteredSources = sources.filter((source) => source.source_type === activeTab);

  async function handleParse(source: KnowledgeSource): Promise<void> {
    setMessage("");
    try {
      await parseKnowledgeSource(source.id);
      await loadData();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "启动解析失败");
    }
  }

  async function handleDelete(source: KnowledgeSource): Promise<void> {
    if (!window.confirm(`确认删除“${source.display_name}”吗？`)) {
      return;
    }
    setMessage("");
    try {
      await deleteKnowledgeSource(source.id);
      await loadData();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "删除来源失败");
    }
  }

  return (
    <section className="knowledge-workbench" data-testid="admin-knowledge-page">
      <header className="knowledge-header">
        <div>
          <h2>知识库</h2>
          <p>管理文件、目录、网址来源，以及解析、检索测试和知识库配置。</p>
        </div>
        <div className="knowledge-header-actions">
          <label className="knowledge-parse-toggle">
            <input type="checkbox" checked={parseNow} onChange={(event) => setParseNow(event.target.checked)} />
            <span>添加后立即解析</span>
          </label>
          <button type="button" className="knowledge-secondary-button" onClick={() => void loadData()}>
            <RefreshCw size={15} className={isLoading ? "admin-spin" : ""} />
            刷新
          </button>
        </div>
      </header>
      {message ? <div className="admin-error">{message}</div> : null}
      <SourceTabs activeTab={activeTab} counts={counts} onChange={setActiveTab} />
      <div className="knowledge-layout">
        <main className="knowledge-main">
          {activeTab === "file" ? (
            <FileSourcePanel
              sources={filteredSources}
              parseNow={parseNow}
              onParse={handleParse}
              onDelete={handleDelete}
              onRefresh={loadData}
            />
          ) : null}
          {activeTab === "directory" ? (
            <DirectorySourcePanel
              sources={filteredSources}
              parseNow={parseNow}
              onDelete={handleDelete}
              onRefresh={loadData}
            />
          ) : null}
          {activeTab === "url" ? (
            <UrlSourcePanel
              sources={filteredSources}
              parseNow={parseNow}
              onParse={handleParse}
              onDelete={handleDelete}
              onRefresh={loadData}
            />
          ) : null}
        </main>
        <aside className="knowledge-aside">
          <RetrievalTestPanel sources={sources} />
          <KnowledgeConfigPanel config={config} onSaved={setConfig} />
          <KnowledgeLogsPanel jobs={jobs} />
        </aside>
      </div>
    </section>
  );
}
