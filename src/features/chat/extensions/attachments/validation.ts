import type { AttachmentKind, AttachmentModelCapability, DraftAttachment } from "./types";

export const MAX_ATTACHMENTS = 5;
export const MAX_ATTACHMENT_SIZE_BYTES = 20 * 1024 * 1024;
export const MAX_TOTAL_ATTACHMENT_SIZE_BYTES = 50 * 1024 * 1024;

export type AttachmentValidationErrorCode =
  | "too_many"
  | "too_large"
  | "total_too_large"
  | "unsupported_type"
  | "model_unsupported";

export interface AttachmentValidationError {
  code: AttachmentValidationErrorCode;
  message: string;
  fileName?: string;
  supportedModels?: string[];
}

export interface AttachmentValidationResult {
  errors: AttachmentValidationError[];
}

const TEXT_MIME_TYPES = new Set(["text/plain", "text/markdown"]);

function extensionForFile(file: File) {
  const index = file.name.lastIndexOf(".");
  return index === -1 ? "" : file.name.slice(index + 1).toLowerCase();
}

export function kindForFile(file: File): AttachmentKind | null {
  const extension = extensionForFile(file);
  const mimeType = file.type.toLowerCase();

  if (
    (extension === "png" && mimeType === "image/png") ||
    ((extension === "jpg" || extension === "jpeg") && mimeType === "image/jpeg") ||
    (extension === "webp" && mimeType === "image/webp")
  ) {
    return "image";
  }

  if (extension === "pdf" && mimeType === "application/pdf") {
    return "pdf";
  }

  if (extension === "txt" && mimeType === "text/plain") {
    return "text";
  }

  if ((extension === "md" || extension === "markdown") && TEXT_MIME_TYPES.has(mimeType)) {
    return "text";
  }

  return null;
}

export function validateDraftFiles(
  files: File[],
  existing: DraftAttachment[],
  capability: AttachmentModelCapability,
): AttachmentValidationResult {
  const errors: AttachmentValidationError[] = [];

  if (existing.length + files.length > MAX_ATTACHMENTS) {
    errors.push({
      code: "too_many",
      message: `Attach up to ${MAX_ATTACHMENTS} files.`,
    });
  }

  const existingSize = existing.reduce((total, attachment) => total + attachment.file.size, 0);
  const newSize = files.reduce((total, file) => total + file.size, 0);

  if (existingSize + newSize > MAX_TOTAL_ATTACHMENT_SIZE_BYTES) {
    errors.push({
      code: "total_too_large",
      message: "Attachments must be 50 MB or less in total.",
    });
  }

  for (const file of files) {
    if (file.size > MAX_ATTACHMENT_SIZE_BYTES) {
      errors.push({
        code: "too_large",
        message: "Attachment must be 20 MB or less.",
        fileName: file.name,
      });
    }

    const kind = kindForFile(file);

    if (!kind) {
      errors.push({
        code: "unsupported_type",
        message: "Unsupported attachment type.",
        fileName: file.name,
      });
      continue;
    }

    if (!capability.supports[kind]) {
      errors.push({
        code: "model_unsupported",
        message: "The selected model does not support this attachment type.",
        fileName: file.name,
        supportedModels: capability.supportedModelsByKind?.[kind] ?? capability.supportedModels,
      });
    }
  }

  return { errors };
}

export function validateDraftsForCapability(
  drafts: DraftAttachment[],
  capability: AttachmentModelCapability,
): AttachmentValidationResult {
  const errors: AttachmentValidationError[] = [];

  for (const draft of drafts) {
    if (capability.supports[draft.kind]) {
      continue;
    }

    errors.push({
      code: "model_unsupported",
      message: "The selected model does not support this attachment type.",
      fileName: draft.file.name,
      supportedModels: capability.supportedModelsByKind?.[draft.kind] ?? capability.supportedModels,
    });
  }

  return { errors };
}
