import { useId, useLayoutEffect, useRef } from "react";
import type { FormEvent, KeyboardEvent } from "react";
import { BookOpen, Cable, Globe2, Loader2, SendHorizontal } from "lucide-react";

import type { ThreadCapabilities } from "../../admin/api";
import "./composer.css";

export type ComposerProps = {
  capabilities: ThreadCapabilities;
  dlubalStatus: string;
  draft: string;
  isLoading: boolean;
  knowledgeStatusMessage: string;
  onDraftChange: (value: string) => void;
  onKeyDown: (event: KeyboardEvent<HTMLTextAreaElement>) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onToggleCapability: (key: keyof ThreadCapabilities) => void | Promise<void>;
};

export function Composer({
  capabilities,
  dlubalStatus,
  draft,
  isLoading,
  knowledgeStatusMessage,
  onDraftChange,
  onKeyDown,
  onSubmit,
  onToggleCapability,
}: ComposerProps) {
  const inputId = useId();
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useLayoutEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) {
      return;
    }
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 160)}px`;
  }, [draft]);

  return (
    <form className="assistant-composer" data-testid="composer-shell" onSubmit={onSubmit}>
      <div className="assistant-composer-box">
        <label className="assistant-sr-only" htmlFor={inputId}>
          消息输入
        </label>
        <textarea
          id={inputId}
          ref={textareaRef}
          data-testid="conversation-input"
          value={draft}
          rows={1}
          aria-label="消息输入"
          onKeyDown={onKeyDown}
          onChange={(event) => onDraftChange(event.target.value)}
          placeholder="输入追问内容"
        />
        <button
          className="assistant-send-button"
          data-testid="conversation-send"
          type="submit"
          disabled={isLoading || !draft.trim()}
          aria-label={isLoading ? "生成中" : "发送"}
          title={isLoading ? "生成中" : "发送"}
        >
          {isLoading ? <Loader2 size={17} className="assistant-spin" /> : <SendHorizontal size={17} />}
        </button>
      </div>
      <div className="assistant-composer-tools" aria-label="输入工具" data-testid="thread-capability-controls">
        <button
          type="button"
          className={`composer-tool-toggle ${capabilities.web_search_enabled ? "is-enabled" : ""}`}
          onClick={() => void onToggleCapability("web_search_enabled")}
          aria-label="联网搜索"
          aria-pressed={capabilities.web_search_enabled}
          title="联网搜索"
        >
          <Globe2 size={15} />
          <span>联网搜索</span>
        </button>
        <button
          type="button"
          className={`composer-tool-toggle ${capabilities.dlubal_knowledge_enabled ? "is-enabled" : ""}`}
          onClick={() => void onToggleCapability("dlubal_knowledge_enabled")}
          aria-label="Dlubal 知识库"
          aria-pressed={capabilities.dlubal_knowledge_enabled}
          title="Dlubal 知识库"
        >
          <BookOpen size={15} />
          <span>Dlubal 知识库</span>
          <strong>{dlubalStatus}</strong>
        </button>
        <button
          type="button"
          className={`composer-tool-toggle ${capabilities.rfem_mcp_enabled ? "is-enabled" : ""}`}
          onClick={() => void onToggleCapability("rfem_mcp_enabled")}
          aria-label="连接 RFEM"
          aria-pressed={capabilities.rfem_mcp_enabled}
          title="连接 RFEM"
        >
          <Cable size={15} />
          <span>连接 RFEM</span>
          <strong>{capabilities.rfem_mcp_enabled ? "已连接" : "未启用"}</strong>
        </button>
      </div>
      {knowledgeStatusMessage ? (
        <div className="composer-tool-warning" role="alert">{knowledgeStatusMessage}</div>
      ) : null}
    </form>
  );
}
