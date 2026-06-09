import { useCallback, useState } from "react";

import { uploadAttachment } from "./api";
import type {
  AttachmentModelCapability,
  AttachmentRecord,
  DraftAttachment,
} from "./types";
import { kindForFile, validateDraftFiles } from "./validation";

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
              .map((error) => (error.fileName ? `${error.fileName}: ${error.message}` : error.message))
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
    async (apiUrl: string, threadId: string): Promise<AttachmentRecord[]> => {
      const uploadingDraft = drafts.find((draft) => draft.status === "uploading");
      if (uploadingDraft) {
        throw new Error("附件正在上传");
      }

      const blockingDraft = drafts.find((draft) => draft.status === "rejected");
      if (blockingDraft) {
        throw new Error(blockingDraft.error || "附件不可用");
      }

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
    [drafts],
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
