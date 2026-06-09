import { useCallback, useState } from "react";

import { uploadAttachment } from "./api";
import type {
  AttachmentModelCapability,
  AttachmentRecord,
  DraftAttachment,
} from "./types";
import { kindForFile, validateDraftFiles, validateDraftsForCapability } from "./validation";

function draftId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `draft-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function filesFromList(files: FileList | File[] | null | undefined): File[] {
  return files ? Array.from(files) : [];
}

function isHandledAttachmentError(error: unknown): boolean {
  return Boolean(
    error &&
      typeof error === "object" &&
      "handledAttachmentStatus" in error &&
      (error as { handledAttachmentStatus?: boolean }).handledAttachmentStatus,
  );
}

function formatValidationError(error: { fileName?: string; message: string; supportedModels?: string[] }): string {
  const prefix = error.fileName ? `${error.fileName}: ` : "";
  const supportedModels =
    error.supportedModels && error.supportedModels.length > 0
      ? ` 支持模型：${error.supportedModels.join(", ")}`
      : "";
  return `${prefix}${error.message}${supportedModels}`;
}

export function useAttachmentDrafts(capability: AttachmentModelCapability) {
  const [drafts, setDrafts] = useState<DraftAttachment[]>([]);
  const [validationError, setValidationError] = useState("");

  const addFiles = useCallback(
    (nextFiles: FileList | File[] | null | undefined): void => {
      const files = filesFromList(nextFiles);
      if (files.length === 0) {
        return;
      }

      setDrafts((current) => {
        const result = validateDraftFiles(files, current, capability);
        if (result.errors.length > 0) {
          setValidationError(
            result.errors
              .map((error) => formatValidationError(error))
              .join(" "),
          );
          return current;
        }

        setValidationError("");
        return [
          ...current,
          ...files.flatMap((file) => {
            const kind = kindForFile(file);
            if (!kind) {
              return [];
            }
            return [
              {
                id: draftId(),
                file,
                kind,
                status: "pending" as const,
                progress: 0,
              },
            ];
          }),
        ];
      });
    },
    [capability],
  );

  const removeDraft = useCallback((id: string): void => {
    setDrafts((current) => current.filter((draft) => draft.id !== id));
    setValidationError("");
  }, []);

  const clearDrafts = useCallback((): void => {
    setDrafts([]);
    setValidationError("");
  }, []);

  const uploadReadyDrafts = useCallback(
    async (apiUrl: string, threadId: string, modelId: string): Promise<AttachmentRecord[]> => {
      const uploadingDraft = drafts.find((draft) => draft.status === "uploading");
      if (uploadingDraft) {
        throw new Error("附件正在上传");
      }

      if (!modelId.trim()) {
        const message = "附件模型能力未加载";
        setValidationError(message);
        throw new Error(message);
      }

      const blockingDraft = drafts.find((draft) => draft.status === "rejected");
      if (blockingDraft) {
        throw new Error(blockingDraft.error || "附件不可用");
      }

      const capabilityResult = validateDraftsForCapability(drafts, capability);
      if (capabilityResult.errors.length > 0) {
        const message = capabilityResult.errors
          .map((error) => formatValidationError(error))
          .join(" ");
        setValidationError(message);
        throw new Error(message);
      }

      setValidationError("");
      const records: AttachmentRecord[] = [];
      for (const draft of drafts) {
        if (draft.status === "ready" && draft.record) {
          records.push(draft.record);
          continue;
        }
        if (draft.status !== "pending" && draft.status !== "error") {
          continue;
        }

        setDrafts((current) =>
          current.map((item) =>
            item.id === draft.id
              ? { ...item, status: "uploading", progress: 0, error: undefined }
              : item,
          ),
        );

        try {
          const record = await uploadAttachment({
            apiUrl,
            threadId,
            file: draft.file,
            modelId,
            onProgress: (progress) => {
              setDrafts((current) =>
                current.map((item) => (item.id === draft.id ? { ...item, progress } : item)),
              );
            },
          });

          if (record.status !== "ready") {
            const nextStatus = record.status === "rejected" || record.status === "error" ? record.status : "error";
            const error = record.error_message || "附件不可用";
            setDrafts((current) =>
              current.map((item) =>
                item.id === draft.id
                  ? { ...item, status: nextStatus, progress: 100, error, record }
                  : item,
              ),
            );
            throw Object.assign(new Error(error), { handledAttachmentStatus: true });
          }

          records.push(record);
          setDrafts((current) =>
            current.map((item) =>
              item.id === draft.id
                ? { ...item, status: "ready", progress: 100, error: undefined, record }
                : item,
            ),
          );
        } catch (error) {
          if (isHandledAttachmentError(error)) {
            throw error;
          }
          const message = error instanceof Error ? error.message : "附件上传失败";
          setDrafts((current) =>
            current.map((item) =>
              item.id === draft.id
                ? { ...item, status: "error", error: message }
                : item,
            ),
          );
          throw error;
        }
      }

      return records;
    },
    [capability, drafts],
  );

  return {
    addFiles,
    clearDrafts,
    drafts,
    removeDraft,
    uploadReadyDrafts,
    validationError,
  };
}
