import { FileText, Folder, Link, type LucideIcon } from "lucide-react";

import type { SourceType } from "../types";

type SourceTabsProps = {
  activeTab: SourceType;
  counts: Record<SourceType, number>;
  onChange: (tab: SourceType) => void;
};

const TABS: Array<{ id: SourceType; label: string; icon: LucideIcon }> = [
  { id: "file", label: "文件", icon: FileText },
  { id: "directory", label: "目录", icon: Folder },
  { id: "url", label: "网址", icon: Link },
];

export function SourceTabs({ activeTab, counts, onChange }: SourceTabsProps) {
  return (
    <div className="knowledge-source-tabs" role="tablist" aria-label="知识来源类型">
      {TABS.map((tab) => {
        const Icon = tab.icon;
        const selected = activeTab === tab.id;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={selected}
            className="knowledge-source-tab"
            onClick={() => onChange(tab.id)}
          >
            <Icon size={16} />
            <span>{tab.label}</span>
            <b>{counts[tab.id]}</b>
          </button>
        );
      })}
    </div>
  );
}
