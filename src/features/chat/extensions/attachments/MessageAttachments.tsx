import { useMemo, useState } from "react";
import { FileText, Image, Paperclip } from "lucide-react";

import { AttachmentDetailDialog } from "./AttachmentDetailDialog";
import type { AttachmentRecord } from "./types";
import "./attachments.css";

type MessageAttachmentsProps = {
  attachments: unknown[];
};

const DEFAULT_API_URL = import.meta.env.VITE_LANGGRAPH_API_URL || "http://127.0.0.1:2024";

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object";
}

function stringField(value: unknown): string | undefined {
  if (typeof value !== "string") {
    return undefined;
  }
  const trimmed = value.trim();
  return trimmed ? trimmed : undefined;
}

function numberField(value: unknown): number | undefined {
  return typeof value === "number" && Number.isFinite(value) ? value : undefined;
}

function normalizeAttachment(value: unknown): AttachmentRecord | null {
  if (!isRecord(value)) {
    return null;
  }

  const attachment_id = stringField(value.attachment_id);
  const display_name = stringField(value.display_name);
  const kind = stringField(value.kind);
  const mime_type = stringField(value.mime_type);
  const status = stringField(value.status);
  const size_bytes = numberField(value.size_bytes);

  if (!attachment_id || !display_name || !kind || !mime_type || !status || size_bytes === undefined) {
    return null;
  }

  if (kind !== "image" && kind !== "pdf" && kind !== "text") {
    return null;
  }

  if (
    status !== "pending" &&
    status !== "uploading" &&
    status !== "stored" &&
    status !== "processing" &&
    status !== "ready" &&
    status !== "rejected" &&
    status !== "error" &&
    status !== "deleted"
  ) {
    return null;
  }

  return {
    attachment_id,
    thread_id: stringField(value.thread_id),
    message_id: typeof value.message_id === "string" || value.message_id === null ? value.message_id : null,
    original_name: stringField(value.original_name),
    display_name,
    kind,
    mime_type,
    size_bytes,
    status: status as AttachmentRecord["status"],
    thumbnail_url: stringField(value.thumbnail_url) ?? null,
    page_count: numberField(value.page_count) ?? null,
    char_count: numberField(value.char_count) ?? null,
    error_message: stringField(value.error_message) ?? null,
  };
}

function formatFileSize(sizeBytes: number): string {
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

function attachmentSummary(attachment: AttachmentRecord): string {
  const parts: string[] = [];
  if (attachment.page_count != null) {
    parts.push(`${attachment.page_count} 页`);
  }
  if (attachment.char_count != null) {
    parts.push(`${attachment.char_count} 字符`);
  }
  parts.push(formatFileSize(attachment.size_bytes));
  return parts.join(" · ");
}

function thumbnailUrl(attachment: AttachmentRecord): string | null {
  const threadId = attachment.thread_id?.trim();
  if (!threadId || attachment.kind !== "image") {
    return null;
  }

  const apiBase = DEFAULT_API_URL.replace(/\/+$/, "");
  return (
    attachment.thumbnail_url ??
    `${apiBase}/api/threads/${encodeURIComponent(threadId)}/attachments/${encodeURIComponent(
      attachment.attachment_id,
    )}/thumbnail`
  );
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

export function MessageAttachments({ attachments }: MessageAttachmentsProps) {
  const normalizedAttachments = useMemo(
    () => attachments.map(normalizeAttachment).filter((item): item is AttachmentRecord => item !== null),
    [attachments],
  );
  const [activeAttachment, setActiveAttachment] = useState<AttachmentRecord | null>(null);
  const [returnFocusElement, setReturnFocusElement] = useState<HTMLElement | null>(null);

  if (normalizedAttachments.length === 0) {
    return null;
  }

  return (
    <>
      <div className="message-attachment-strip" aria-label="消息附件">
        {normalizedAttachments.map((attachment) => {
          const thumbnailSrc = thumbnailUrl(attachment);
          return (
            <button
              type="button"
              key={attachment.attachment_id}
              className="message-attachment-card"
              aria-label={`打开附件 ${attachment.display_name}`}
              onClick={(event) => {
                setReturnFocusElement(event.currentTarget);
                setActiveAttachment(attachment);
              }}
            >
              <div className="message-attachment-media" aria-hidden="true">
                {thumbnailSrc ? (
                  <img className="message-attachment-thumbnail" src={thumbnailSrc} alt="" />
                ) : (
                  <div className="message-attachment-icon">{kindIcon(attachment.kind)}</div>
                )}
              </div>
              <div className="message-attachment-body">
                <strong>{attachment.display_name}</strong>
                <span>
                  {attachment.kind} · {attachment.status}
                </span>
                <em>{attachmentSummary(attachment)}</em>
              </div>
            </button>
          );
        })}
      </div>
      {activeAttachment ? (
        <AttachmentDetailDialog
          attachment={activeAttachment}
          returnFocusElement={returnFocusElement}
          onClose={() => setActiveAttachment(null)}
        />
      ) : null}
    </>
  );
}
