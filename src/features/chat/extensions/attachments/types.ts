export type AttachmentKind = "image" | "pdf" | "text";

export type AttachmentStatus =
  | "pending"
  | "uploading"
  | "stored"
  | "processing"
  | "ready"
  | "rejected"
  | "error"
  | "deleted";

export interface AttachmentRecord {
  attachment_id: string;
  thread_id?: string;
  message_id?: string | null;
  original_name?: string;
  display_name: string;
  kind: AttachmentKind;
  mime_type: string;
  size_bytes: number;
  status: AttachmentStatus;
  thumbnail_url?: string | null;
  page_count?: number | null;
  char_count?: number | null;
  error_message?: string | null;
}

export interface DraftAttachment {
  id: string;
  file: File;
  kind: AttachmentKind;
  status: AttachmentStatus;
  progress: number;
  error?: string;
  record?: AttachmentRecord;
}

export interface AttachmentModelSupport {
  name: string;
  image: boolean;
  pdf: boolean;
  text: boolean;
}

export interface AttachmentModelCapability {
  supports: Record<AttachmentKind, boolean>;
  supportedModels: string[];
  supportedModelsByKind?: Record<AttachmentKind, string[]>;
  defaultModel?: string;
  modelsByName?: Record<string, AttachmentModelSupport>;
}
