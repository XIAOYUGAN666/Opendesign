import type {
  Attachment,
  AttachmentAdapter,
  CompleteAttachment,
  PendingAttachment,
  ThreadUserMessagePart,
} from "@assistant-ui/react";

import { deleteAttachment, uploadAttachment, type UploadedAttachment } from "./api";

type AdapterAddInput = {
  file: File;
};

type OpenDesignAttachmentMetadata = {
  attachment_id: string;
  filename: string;
  virtual_path: string;
};

export type OpenDesignPendingAttachment = PendingAttachment & {
  uploaded: UploadedAttachment;
  metadata: OpenDesignAttachmentMetadata;
};

export type OpenDesignCompleteAttachment = CompleteAttachment & {
  uploaded: UploadedAttachment;
  metadata: OpenDesignAttachmentMetadata;
};

export type OpenDesignAttachmentAdapter = Omit<AttachmentAdapter, "add" | "send"> & {
  add(state: AdapterAddInput): Promise<OpenDesignPendingAttachment>;
  send(attachment: OpenDesignPendingAttachment): Promise<OpenDesignCompleteAttachment>;
};

function attachmentKind(mimeType: string): "image" | "document" | "file" {
  if (mimeType.startsWith("image/")) return "image";
  if (mimeType === "application/pdf" || mimeType.startsWith("text/")) return "document";
  return "file";
}

function attachmentMetadata(uploaded: UploadedAttachment): OpenDesignAttachmentMetadata {
  return {
    attachment_id: uploaded.attachment_id,
    filename: uploaded.filename,
    virtual_path: uploaded.virtual_path,
  };
}

function contentForUploaded(uploaded: UploadedAttachment): ThreadUserMessagePart[] {
  if (uploaded.mime_type.startsWith("image/")) {
    return [{
      type: "image",
      image: uploaded.url,
      filename: uploaded.filename,
    }];
  }
  return [{
    type: "file",
    data: uploaded.url,
    mimeType: uploaded.mime_type,
    filename: uploaded.filename,
  }];
}

function uploadedFromAttachment(attachment: Attachment): UploadedAttachment | undefined {
  return (attachment as Partial<OpenDesignPendingAttachment>).uploaded;
}

export function createOpenDesignAttachmentAdapter(input: {
  threadId: string;
  fetchImpl?: typeof fetch;
}): OpenDesignAttachmentAdapter {
  const adapter = {
    accept: "image/png,image/jpeg,image/webp,application/pdf,text/plain,text/markdown",
    async add({ file }: AdapterAddInput): Promise<OpenDesignPendingAttachment> {
      const uploaded = await uploadAttachment({
        threadId: input.threadId,
        file,
        fetchImpl: input.fetchImpl,
      });
      return {
        id: uploaded.attachment_id,
        type: attachmentKind(uploaded.mime_type),
        name: uploaded.filename,
        contentType: uploaded.mime_type,
        file,
        status: { type: "requires-action", reason: "composer-send" },
        uploaded,
        metadata: attachmentMetadata(uploaded),
      };
    },
    async send(attachment: OpenDesignPendingAttachment): Promise<OpenDesignCompleteAttachment> {
      const uploaded = attachment.uploaded;
      return {
        id: uploaded.attachment_id,
        type: attachmentKind(uploaded.mime_type),
        name: uploaded.filename,
        contentType: uploaded.mime_type,
        file: attachment.file,
        status: { type: "complete" },
        content: contentForUploaded(uploaded),
        uploaded,
        metadata: attachmentMetadata(uploaded),
      };
    },
    async remove(attachment: Attachment): Promise<void> {
      const uploaded = uploadedFromAttachment(attachment);
      if (!uploaded) return;
      await deleteAttachment({
        attachmentId: uploaded.attachment_id,
        fetchImpl: input.fetchImpl,
      });
    },
  } satisfies AttachmentAdapter;

  return adapter;
}
