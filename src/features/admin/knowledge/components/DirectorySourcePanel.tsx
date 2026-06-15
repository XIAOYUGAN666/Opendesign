import { CheckCircle2, Folder, Plus, RotateCw } from "lucide-react";
import { useRef, useState } from "react";

import { addKnowledgeDirectory, uploadKnowledgeFiles } from "../api";
import { isNativeDesktop, pickKnowledgeDirectory } from "../nativeDialog";
import type { KnowledgeSource } from "../types";
import { SourceList } from "./SourceList";

type DirectorySourcePanelProps = {
  sources: KnowledgeSource[];
  parseNow: boolean;
  onDelete: (source: KnowledgeSource) => Promise<void>;
  onRefresh: () => Promise<void>;
};

export function DirectorySourcePanel({
  sources,
  parseNow,
  onDelete,
  onRefresh,
}: DirectorySourcePanelProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isAdding, setIsAdding] = useState(false);

  async function chooseDirectory(): Promise<void> {
    if (!isNativeDesktop()) {
      inputRef.current?.click();
      return;
    }
    const path = await pickKnowledgeDirectory();
    if (!path) {
      return;
    }
    setIsAdding(true);
    try {
      await addKnowledgeDirectory(path, parseNow);
      await onRefresh();
    } finally {
      setIsAdding(false);
    }
  }

  async function uploadDirectory(files: FileList | null): Promise<void> {
    const selected = Array.from(files ?? []);
    if (selected.length === 0) {
      return;
    }
    setIsAdding(true);
    try {
      await uploadKnowledgeFiles(selected, parseNow);
      await onRefresh();
    } finally {
      setIsAdding(false);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
    }
  }

  async function addDirectoryFromPrompt(): Promise<void> {
    const path = window.prompt("请输入目录路径");
    if (!path) {
      return;
    }
    setIsAdding(true);
    try {
      await addKnowledgeDirectory(path, parseNow);
      await onRefresh();
    } finally {
      setIsAdding(false);
    }
  }

  return (
    <section className="knowledge-panel">
      <header className="knowledge-panel-header">
        <div>
          <h3>目录列表</h3>
          <p>可选择目录上传文件，也可按本机路径导入。</p>
        </div>
        <div className="knowledge-panel-actions">
          <button type="button" className="knowledge-secondary-button" onClick={() => void addDirectoryFromPrompt()}>
            按路径导入
          </button>
          <button type="button" className="knowledge-primary-button" onClick={() => void chooseDirectory()}>
            {isAdding ? <RotateCw size={16} className="admin-spin" /> : <Plus size={16} />}
            添加目录
          </button>
        </div>
      </header>
      <input
        ref={inputRef}
        type="file"
        multiple
        hidden
        accept=".pdf,.txt,.md,.docx"
        onChange={(event) => void uploadDirectory(event.currentTarget.files)}
        {...({ webkitdirectory: "", directory: "" } as Record<string, string>)}
      />
      <SourceList
        sources={sources}
        icon={Folder}
        emptyText="暂无目录"
        onDelete={onDelete}
        statusIcon={CheckCircle2}
      />
    </section>
  );
}
