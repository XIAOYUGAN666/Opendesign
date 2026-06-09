import { FileText, Image, Paperclip, X } from "lucide-react";

import type { DraftAttachment } from "./types";
import "./attachments.css";

type AttachmentStripProps = {
  drafts: DraftAttachment[];
  onRemove: (id: string) => void;
};

function kindIcon(kind: DraftAttachment["kind"]) {
  if (kind === "image") {
    return <Image size={15} />;
  }
  if (kind === "pdf" || kind === "text") {
    return <FileText size={15} />;
  }
  return <Paperclip size={15} />;
}

export function AttachmentStrip({ drafts, onRemove }: AttachmentStripProps) {
  if (drafts.length === 0) {
    return null;
  }

  return (
    <div className="attachment-draft-strip" aria-label="待发送附件">
      {drafts.map((draft) => (
        <div className={`attachment-draft-card is-${draft.status}`} key={draft.id}>
          <div className="attachment-draft-icon" aria-hidden="true">
            {kindIcon(draft.kind)}
          </div>
          <div className="attachment-draft-body">
            <strong>{draft.file.name}</strong>
            <span>
              {draft.kind} · {draft.status}
              {draft.status === "uploading" ? ` · ${draft.progress}%` : null}
            </span>
            {draft.error ? <em>{draft.error}</em> : null}
          </div>
          <button
            type="button"
            className="attachment-draft-remove"
            aria-label={`移除附件 ${draft.file.name}`}
            onClick={() => onRemove(draft.id)}
          >
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}
