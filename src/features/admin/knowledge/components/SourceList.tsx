import { RefreshCw, Trash2, type LucideIcon } from "lucide-react";

import type { KnowledgeSource } from "../types";

type SourceListProps = {
  sources: KnowledgeSource[];
  icon: LucideIcon;
  emptyText: string;
  onParse?: (source: KnowledgeSource) => Promise<void>;
  onDelete: (source: KnowledgeSource) => Promise<void>;
  statusIcon?: LucideIcon;
};

function statusText(source: KnowledgeSource): string {
  if (!source.enabled) return "已停用";
  if (source.status === "indexed") return "已解析";
  if (source.status === "parsing") return "解析中";
  if (source.status === "failed") return "失败";
  return "待解析";
}

function formatSize(size?: number | null): string {
  if (!size) return "";
  if (size < 1024 * 1024) return `${Math.max(1, Math.round(size / 1024))} KB`;
  return `${(size / 1024 / 1024).toFixed(1)} MB`;
}

function formatTime(value?: string): string {
  if (!value) return "";
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

export function SourceList({
  sources,
  icon: Icon,
  emptyText,
  onParse,
  onDelete,
  statusIcon: StatusIcon,
}: SourceListProps) {
  if (sources.length === 0) {
    return <div className="knowledge-empty">{emptyText}</div>;
  }
  return (
    <div className="knowledge-source-list">
      {sources.map((source) => (
        <article className="knowledge-source-row" key={source.id}>
          <div className="knowledge-source-icon">
            <Icon size={22} />
          </div>
          <div className="knowledge-source-main">
            <strong>{source.display_name}</strong>
            <span>
              {formatTime(source.updated_at)}
              {source.size_bytes ? ` · ${formatSize(source.size_bytes)}` : ""}
              {source.chunk_count ? ` · ${source.chunk_count} 分块` : ""}
            </span>
            <small>{source.uri}</small>
          </div>
          <div className="knowledge-source-actions">
            <span className={`knowledge-dot is-${source.status}`} aria-label={statusText(source)}>
              {StatusIcon ? <StatusIcon size={14} /> : null}
            </span>
            {onParse ? (
              <button
                type="button"
                className="knowledge-icon-button"
                title="解析"
                aria-label={`解析 ${source.display_name}`}
                onClick={() => void onParse(source)}
              >
                <RefreshCw size={15} />
              </button>
            ) : null}
            <button
              type="button"
              className="knowledge-icon-button is-danger"
              title="删除"
              aria-label={`删除 ${source.display_name}`}
              onClick={() => void onDelete(source)}
            >
              <Trash2 size={15} />
            </button>
          </div>
        </article>
      ))}
    </div>
  );
}
