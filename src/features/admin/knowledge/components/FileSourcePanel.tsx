import { FileText, Plus, Upload } from "lucide-react";
import { useRef, useState } from "react";

import { importKnowledgeFilePaths, uploadKnowledgeFiles } from "../api";
import { isNativeDesktop, pickKnowledgeFiles } from "../nativeDialog";
import type { KnowledgeSource } from "../types";
import { SourceList } from "./SourceList";

type FileSourcePanelProps = {
  sources: KnowledgeSource[];
  parseNow: boolean;
  onParse: (source: KnowledgeSource) => Promise<void>;
  onDelete: (source: KnowledgeSource) => Promise<void>;
  onRefresh: () => Promise<void>;
};

export function FileSourcePanel({
  sources,
  parseNow,
  onParse,
  onDelete,
  onRefresh,
}: FileSourcePanelProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [isUploading, setIsUploading] = useState(false);

  async function chooseFiles(): Promise<void> {
    if (!isNativeDesktop()) {
      inputRef.current?.click();
      return;
    }
    const paths = await pickKnowledgeFiles();
    if (paths.length === 0) {
      return;
    }
    setIsUploading(true);
    try {
      await importKnowledgeFilePaths(paths, parseNow);
      await onRefresh();
    } finally {
      setIsUploading(false);
    }
  }

  async function upload(files: FileList | null): Promise<void> {
    const selected = Array.from(files ?? []);
    if (selected.length === 0) {
      return;
    }
    setIsUploading(true);
    try {
      await uploadKnowledgeFiles(selected, parseNow);
      await onRefresh();
    } finally {
      setIsUploading(false);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
    }
  }

  return (
    <section className="knowledge-panel">
      <header className="knowledge-panel-header">
        <div>
          <h3>文件列表</h3>
          <p>支持 PDF、TXT、MD、DOCX。扫描件 OCR 先保留接口。</p>
        </div>
        <button type="button" className="knowledge-primary-button" onClick={() => void chooseFiles()}>
          <Plus size={16} />
          添加文件
        </button>
      </header>
      <button
        type="button"
        className="knowledge-dropzone"
        onClick={() => void chooseFiles()}
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          void upload(event.dataTransfer.files);
        }}
      >
        <Upload size={24} />
        <span>{isUploading ? "正在上传" : "拖拽文件到这里，或点击添加文件"}</span>
        <small>当前支持 PDF、TXT、MD、DOCX</small>
      </button>
      <input
        ref={inputRef}
        type="file"
        multiple
        hidden
        accept=".pdf,.txt,.md,.docx"
        onChange={(event) => void upload(event.currentTarget.files)}
      />
      <SourceList
        sources={sources}
        icon={FileText}
        emptyText="暂无文件"
        onParse={onParse}
        onDelete={onDelete}
      />
    </section>
  );
}
