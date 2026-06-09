import { useEffect, useMemo, useRef, useState } from "react";
import { Download, FileText, Image, Paperclip, Copy, X } from "lucide-react";

import type { AttachmentRecord } from "./types";

const DEFAULT_API_URL = import.meta.env.VITE_LANGGRAPH_API_URL || "http://127.0.0.1:2024";

type AttachmentDetailDialogProps = {
  attachment: AttachmentRecord;
  onClose: () => void;
  returnFocusElement?: HTMLElement | null;
};

function apiBaseUrl() {
  return DEFAULT_API_URL.replace(/\/+$/, "");
}

function attachmentUrl(attachment: AttachmentRecord, action: "download" | "content" | "thumbnail") {
  const threadId = attachment.thread_id?.trim();
  if (!threadId) {
    return null;
  }
  const base = apiBaseUrl();
  return `${base}/api/threads/${encodeURIComponent(threadId)}/attachments/${encodeURIComponent(
    attachment.attachment_id,
  )}/${action}`;
}

function kindIcon(kind: AttachmentRecord["kind"]) {
  if (kind === "image") {
    return <Image size={16} />;
  }
  if (kind === "pdf" || kind === "text") {
    return <FileText size={16} />;
  }
  return <Paperclip size={16} />;
}

function fileSizeLabel(sizeBytes: number): string {
  if (!Number.isFinite(sizeBytes) || sizeBytes <= 0) {
    return "0 B";
  }
  const units = ["B", "KB", "MB", "GB"];
  let value = sizeBytes;
  let unitIndex = 0;
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024;
    unitIndex += 1;
  }
  const rounded = value >= 10 || Number.isInteger(value) ? Math.round(value) : Math.round(value * 10) / 10;
  return `${rounded} ${units[unitIndex]}`;
}

async function responseTextContent(response: Response): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data === "string") {
      return data;
    }
    if (data && typeof data === "object") {
      const raw = data as { text?: unknown; content?: unknown };
      if (typeof raw.text === "string") {
        return raw.text;
      }
      if (typeof raw.content === "string") {
        return raw.content;
      }
    }
  } catch {
    // Fall back to plain text below.
  }

  try {
    return await response.text();
  } catch {
    return "";
  }
}

export function AttachmentDetailDialog({
  attachment,
  onClose,
  returnFocusElement,
}: AttachmentDetailDialogProps) {
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const [statusMessage, setStatusMessage] = useState("");

  const isReady = attachment.status === "ready";
  const downloadHref = useMemo(
    () => (isReady ? attachmentUrl(attachment, "download") : null),
    [attachment, isReady],
  );
  const contentHref = useMemo(() => attachmentUrl(attachment, "content"), [attachment]);
  const thumbnailHref = useMemo(() => attachmentUrl(attachment, "thumbnail"), [attachment]);
  const threadMissing = !attachment.thread_id?.trim();
  const canCopyExtractedText =
    Boolean(contentHref) &&
    !threadMissing &&
    isReady &&
    attachment.kind !== "image" &&
    attachment.char_count != null &&
    attachment.char_count > 0;

  useEffect(() => {
    openerRef.current =
      returnFocusElement ??
      (document.activeElement instanceof HTMLElement ? document.activeElement : null);
    closeButtonRef.current?.focus();
    return () => {
      openerRef.current?.focus();
    };
  }, [returnFocusElement]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
        return;
      }
      if (event.key !== "Tab") {
        return;
      }
      const focusable = Array.from(
        dialogRef.current?.querySelectorAll<HTMLElement>(
          'a[href], button:not(:disabled), textarea, input, select, [tabindex]:not([tabindex="-1"])',
        ) ?? [],
      ).filter((element) => !element.hasAttribute("disabled") && element.tabIndex !== -1);
      if (focusable.length === 0) {
        event.preventDefault();
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [onClose]);

  async function copyExtractedText() {
    if (!canCopyExtractedText || !contentHref) {
      setStatusMessage("该附件没有可复制的提取文本。");
      return;
    }

    try {
      const response = await fetch(contentHref);
      if (!response.ok) {
        throw new Error(`附件内容加载失败: ${response.status}`);
      }
      const extractedText = await responseTextContent(response);
      await navigator.clipboard.writeText(extractedText);
      setStatusMessage("已复制提取文本。");
    } catch {
      setStatusMessage("复制提取文本失败。");
    }
  }

  return (
    <div className="attachment-detail-backdrop" onClick={onClose}>
      <div
        ref={dialogRef}
        className="attachment-detail-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="attachment-detail-title"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="attachment-detail-header">
          <div className="attachment-detail-title-row">
            <div className="attachment-detail-icon" aria-hidden="true">
              {kindIcon(attachment.kind)}
            </div>
            <div className="attachment-detail-title-copy">
              <h2 id="attachment-detail-title">{attachment.display_name}</h2>
              <p>
                {attachment.kind} · {attachment.status} · {fileSizeLabel(attachment.size_bytes)}
                {attachment.page_count ? ` · ${attachment.page_count} 页` : null}
                {attachment.char_count ? ` · ${attachment.char_count} 字符` : null}
              </p>
            </div>
          </div>
          <button
            type="button"
            className="attachment-detail-close"
            aria-label="关闭"
            ref={closeButtonRef}
            onClick={onClose}
          >
            <X size={16} />
          </button>
        </header>

        <section className="attachment-detail-preview" aria-label="附件轻量预览">
          {attachment.kind === "image" && thumbnailHref ? (
            <img
              className="attachment-detail-thumbnail"
              src={thumbnailHref}
              alt=""
              aria-hidden="true"
            />
          ) : (
            <div className="attachment-detail-placeholder" aria-hidden="true">
              {kindIcon(attachment.kind)}
            </div>
          )}
        </section>

        <div className="attachment-detail-actions">
          {downloadHref ? (
            <a
              className="attachment-detail-action"
              href={downloadHref}
              download
            >
              <Download size={15} />
              <span>下载</span>
            </a>
          ) : (
            <button type="button" className="attachment-detail-action is-disabled" disabled>
              <Download size={15} />
              <span>下载</span>
            </button>
          )}
          <button
            type="button"
            className="attachment-detail-action"
            onClick={() => void copyExtractedText()}
            disabled={!canCopyExtractedText}
          >
            <Copy size={15} />
            <span>复制提取文本</span>
          </button>
        </div>

        {statusMessage ? (
          <p className="attachment-detail-status" role="status">
            {statusMessage}
          </p>
        ) : null}
      </div>
    </div>
  );
}
