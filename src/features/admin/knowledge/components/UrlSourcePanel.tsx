import { Link, Plus } from "lucide-react";
import { useState } from "react";

import { addKnowledgeUrls } from "../api";
import type { KnowledgeSource } from "../types";
import { SourceList } from "./SourceList";
import { UrlDialog } from "./UrlDialog";

type UrlSourcePanelProps = {
  sources: KnowledgeSource[];
  parseNow: boolean;
  onParse: (source: KnowledgeSource) => Promise<void>;
  onDelete: (source: KnowledgeSource) => Promise<void>;
  onRefresh: () => Promise<void>;
};

export function UrlSourcePanel({
  sources,
  parseNow,
  onParse,
  onDelete,
  onRefresh,
}: UrlSourcePanelProps) {
  const [isDialogOpen, setIsDialogOpen] = useState(false);

  async function submitUrls(urls: string[]): Promise<void> {
    await addKnowledgeUrls(urls, parseNow);
    await onRefresh();
  }

  return (
    <section className="knowledge-panel">
      <header className="knowledge-panel-header">
        <div>
          <h3>网址列表</h3>
          <p>一行一个网址，适合公开网页和在线文档。</p>
        </div>
        <button type="button" className="knowledge-primary-button" onClick={() => setIsDialogOpen(true)}>
          <Plus size={16} />
          添加网址
        </button>
      </header>
      <SourceList
        sources={sources}
        icon={Link}
        emptyText="暂无数据"
        onParse={onParse}
        onDelete={onDelete}
      />
      {isDialogOpen ? <UrlDialog onClose={() => setIsDialogOpen(false)} onSubmit={submitUrls} /> : null}
    </section>
  );
}
