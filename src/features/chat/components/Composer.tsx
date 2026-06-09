import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import type { ClipboardEvent, DragEvent, FormEvent, KeyboardEvent } from "react";
import {
  BookOpen,
  Cable,
  Check,
  ChevronDown,
  Globe2,
  Loader2,
  Plus,
  SendHorizontal,
  SlidersHorizontal,
  Square,
} from "lucide-react";

import type { ThreadCapabilities } from "../../admin/api";
import { AttachmentStrip } from "../extensions/attachments/AttachmentStrip";
import type { DraftAttachment } from "../extensions/attachments/types";
import "./composer.css";

const ATTACHMENT_ACCEPT =
  ".png,.jpg,.jpeg,.webp,.pdf,.txt,.md,.markdown,image/png,image/jpeg,image/webp,application/pdf,text/plain,text/markdown";

export type ComposerProps = {
  attachmentDrafts?: DraftAttachment[];
  attachmentError?: string;
  capabilities: ThreadCapabilities;
  dlubalStatus: string;
  draft: string;
  isLoading: boolean;
  isSendDisabled?: boolean;
  isSubmitting?: boolean;
  isStopping: boolean;
  knowledgeStatusMessage: string;
  onAddAttachmentFiles?: (files: FileList | File[]) => void;
  onDraftChange: (value: string) => void;
  onKeyDown: (event: KeyboardEvent<HTMLTextAreaElement>) => void;
  onRemoveAttachment?: (id: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onToggleCapability: (key: keyof ThreadCapabilities) => void | Promise<void>;
  sendDisabledReason?: string;
};

export function Composer({
  attachmentDrafts = [],
  attachmentError = "",
  capabilities,
  dlubalStatus,
  draft,
  isLoading,
  isSendDisabled,
  isSubmitting = false,
  isStopping,
  knowledgeStatusMessage,
  onAddAttachmentFiles,
  onDraftChange,
  onKeyDown,
  onRemoveAttachment,
  onSubmit,
  onToggleCapability,
  sendDisabledReason,
}: ComposerProps) {
  const inputId = useId();
  const menuId = useId();
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);
  const toolsButtonRef = useRef<HTMLButtonElement | null>(null);
  const [isToolsOpen, setIsToolsOpen] = useState(false);
  const hasDraft = draft.trim().length > 0;
  const isStopAction = isLoading && !hasDraft;
  const submitLabel = isStopping ? "正在停止" : isStopAction ? "停止生成" : "发送";
  const isExternallyDisabled = Boolean((isSendDisabled || isSubmitting) && !isStopAction);
  const finalSubmitLabel = isExternallyDisabled ? sendDisabledReason || "无法发送" : submitLabel;

  function addFiles(files: FileList | File[]): void {
    onAddAttachmentFiles?.(files);
  }

  function onPaste(event: ClipboardEvent<HTMLFormElement>): void {
    const files = Array.from(event.clipboardData.files);
    if (files.length === 0) {
      return;
    }
    event.preventDefault();
    addFiles(files);
  }

  function onDrop(event: DragEvent<HTMLFormElement>): void {
    const files = Array.from(event.dataTransfer.files);
    if (files.length === 0) {
      return;
    }
    event.preventDefault();
    addFiles(files);
  }

  function onDragOver(event: DragEvent<HTMLFormElement>): void {
    if (Array.from(event.dataTransfer.types).includes("Files")) {
      event.preventDefault();
    }
  }

  useLayoutEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) {
      return;
    }
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 170)}px`;
  }, [draft]);

  useEffect(() => {
    if (!isToolsOpen) {
      return;
    }

    function onPointerDown(event: PointerEvent): void {
      const target = event.target as Node;
      if (menuRef.current?.contains(target) || toolsButtonRef.current?.contains(target)) {
        return;
      }
      setIsToolsOpen(false);
    }

    function onDocumentKeyDown(event: globalThis.KeyboardEvent): void {
      if (event.key === "Escape") {
        setIsToolsOpen(false);
        toolsButtonRef.current?.focus();
      }
    }

    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onDocumentKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onDocumentKeyDown);
    };
  }, [isToolsOpen]);

  return (
    <form
      className="assistant-composer"
      data-testid="composer-shell"
      onDragOver={onDragOver}
      onDrop={onDrop}
      onPaste={onPaste}
      onSubmit={onSubmit}
    >
      <div className="assistant-composer-box">
        <AttachmentStrip drafts={attachmentDrafts} onRemove={(id) => onRemoveAttachment?.(id)} />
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
          placeholder="发送消息...（@ 以提及，/ 用于命令）"
        />
        <div className="assistant-composer-footer">
          <input
            ref={fileInputRef}
            className="assistant-sr-only"
            type="file"
            multiple
            accept={ATTACHMENT_ACCEPT}
            aria-label="添加附件"
            onChange={(event) => {
              addFiles(event.currentTarget.files ?? []);
              event.currentTarget.value = "";
            }}
          />
          <button
            type="button"
            className="assistant-plus-button"
            aria-label="添加附件"
            title="添加附件"
            onClick={() => fileInputRef.current?.click()}
          >
            <Plus size={18} />
          </button>
          <div className="assistant-composer-actions">
            <div className="assistant-tools-menu-wrap">
              <button
                ref={toolsButtonRef}
                type="button"
                className="assistant-tools-button"
                aria-label="打开工具菜单"
                aria-haspopup="menu"
                aria-expanded={isToolsOpen}
                aria-controls={isToolsOpen ? menuId : undefined}
                onClick={() => setIsToolsOpen((open) => !open)}
              >
                <SlidersHorizontal size={16} />
                <span>Tools</span>
                <ChevronDown size={14} />
              </button>
              {isToolsOpen ? (
                <div
                  ref={menuRef}
                  id={menuId}
                  className="assistant-tools-menu"
                  role="menu"
                  aria-label="工具菜单"
                >
                  <button
                    type="button"
                    role="menuitemcheckbox"
                    aria-checked={capabilities.web_search_enabled}
                    className={`assistant-tool-menu-item ${
                      capabilities.web_search_enabled ? "is-enabled" : ""
                    }`}
                    onClick={() => void onToggleCapability("web_search_enabled")}
                  >
                    <Globe2 size={17} />
                    <span>联网搜索</span>
                    {capabilities.web_search_enabled ? <Check size={16} /> : null}
                  </button>
                  <button
                    type="button"
                    role="menuitemcheckbox"
                    aria-checked={capabilities.dlubal_knowledge_enabled}
                    className={`assistant-tool-menu-item ${
                      capabilities.dlubal_knowledge_enabled ? "is-enabled" : ""
                    }`}
                    onClick={() => void onToggleCapability("dlubal_knowledge_enabled")}
                  >
                    <BookOpen size={17} />
                    <span>Dlubal 知识库</span>
                    <strong>{dlubalStatus}</strong>
                    {capabilities.dlubal_knowledge_enabled ? <Check size={16} /> : null}
                  </button>
                  <a
                    role="menuitem"
                    className="assistant-tool-menu-item"
                    href="/connectors"
                    onClick={() => setIsToolsOpen(false)}
                  >
                    <Cable size={17} />
                    <span>连接器</span>
                    <strong>工业软件</strong>
                  </a>
                </div>
              ) : null}
            </div>
            <button
              className={`assistant-send-button ${isStopAction ? "is-stop" : ""}`}
              data-testid="conversation-send"
              type="submit"
              disabled={isStopping || isExternallyDisabled || (!isStopAction && !hasDraft)}
              aria-label={finalSubmitLabel}
              title={finalSubmitLabel}
            >
              {isStopping ? (
                <Loader2 size={17} className="assistant-spin" />
              ) : isStopAction ? (
                <Square size={16} />
              ) : (
                <SendHorizontal size={17} />
              )}
            </button>
          </div>
        </div>
      </div>
      {knowledgeStatusMessage ? (
        <div className="composer-tool-warning" role="alert">
          {knowledgeStatusMessage}
        </div>
      ) : null}
      {attachmentError ? (
        <div className="composer-tool-warning" role="alert">
          {attachmentError}
        </div>
      ) : null}
    </form>
  );
}
