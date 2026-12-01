"use client";
import { createContext, useContext } from "react";
import type {
  AssistantRuntime,
  AttachmentAdapter,
  PendingAttachment,
  ThreadUserMessagePart,
} from "@assistant-ui/react";
import {
  AttachmentsClient,
  AttachmentRequestError,
  type AttachmentView,
} from "@/features/attachments/public/attachments-client";
import { AttachmentControlClient } from "@/features/attachments/control/attachments-client";

export const AttachmentInputContext = createContext<
  { captureInput: () => void; addFiles: (files: File[]) => void } | undefined
>(undefined);
export const useCaptureAttachmentInput = () =>
  useContext(AttachmentInputContext)?.captureInput;
export const usePasteAttachmentInput = () =>
  useContext(AttachmentInputContext)?.addFiles;

export function createChatAttachmentAdapter(options: {
  api: AttachmentsClient;
  control: AttachmentControlClient;
  runtime?: () => AssistantRuntime;
}) {
  let boundRuntime: AssistantRuntime | undefined;
  const runtime = () => {
    const current = options.runtime?.() ?? boundRuntime;
    if (!current) throw new AttachmentRequestError("runtimeUnavailable");
    return current;
  };
  type Job = {
    controller: AbortController;
    owner: string;
    size: number;
    id?: string;
    preview?: string;
  };
  const jobs = new Map<string, Job>();
  let inputOwner: string | undefined;
  const owner = () => runtime().threads.getState().mainThreadId;
  const captureInput = () => {
    inputOwner = owner();
  };
  const cleanup = (id: string) => {
    const job = jobs.get(id);
    if (job?.preview) URL.revokeObjectURL(job.preview);
    jobs.delete(id);
  };
  const adapter: AttachmentAdapter = {
    accept: "*",
    async *add({ file }) {
      const localOwner = owner();
      if (inputOwner && inputOwner !== localOwner)
        throw new AttachmentRequestError("threadChanged");
      const id = crypto.randomUUID();
      const controller = new AbortController();
      const job: Job = { controller, owner: localOwner, size: file.size };
      jobs.set(id, job);
      const pending: PendingAttachment = {
        id,
        type: file.type.startsWith("image/") ? "image" : "file",
        name: file.name,
        file,
        contentType: file.type,
        status: { type: "running", reason: "uploading", progress: 0 },
      };
      yield pending;
      try {
        const policy = await options.api.policy(controller.signal);
        const sameOwner = [...jobs.values()].filter(
          (item) => item.owner === localOwner,
        );
        if (
          file.size > policy.maxFileBytes! ||
          sameOwner.length > policy.maxFilesPerMessage! ||
          sameOwner.reduce((sum, item) => sum + item.size, 0) >
            policy.maxMessageBytes!
        )
          throw new AttachmentRequestError("uploadBudgetExceeded");
        const thread = runtime().threads.getItemById(localOwner);
        const { remoteId } = await thread.initialize();
        controller.signal.throwIfAborted();
        if (owner() !== localOwner)
          throw new AttachmentRequestError("threadChanged");
        const registered = await options.control.createUpload(
          remoteId,
          {
            filename: file.name,
            mimeType: file.type || "application/octet-stream",
          },
          controller.signal,
        );
        job.id = registered.id;
        let uploaded: AttachmentView | undefined;
        let failure: unknown;
        let failed = false;
        let settled = false;
        let progress = 0;
        let revision = 0;
        let wake: (() => void) | undefined;
        const completed = options.api
          .upload(registered.id, file, {
            signal: controller.signal,
            onProgress: (value) => {
              progress = value;
              revision++;
              wake?.();
            },
          })
          .then(
            (view) => {
              uploaded = view;
            },
            (error: unknown) => {
              failed = true;
              failure = error;
            },
          )
          .finally(() => {
            settled = true;
            wake?.();
          });
        while (!settled) {
          const observed = revision;
          await new Promise<void>((resolve) => {
            wake = resolve;
            if (settled || revision !== observed) resolve();
          });
          if (!settled)
            yield {
              ...pending,
              status: { type: "running", reason: "uploading", progress },
            };
        }
        await completed;
        if (failed) throw failure;
        if (!uploaded) throw new AttachmentRequestError("contractViolation");
        controller.signal.throwIfAborted();
        if (owner() !== localOwner)
          throw new AttachmentRequestError("threadChanged");
        const content: ThreadUserMessagePart[] = [
          {
            type: "file",
            sourceType: "id",
            data: uploaded.id,
            filename: uploaded.filename,
            mimeType: uploaded.mimeType,
          },
        ];
        if (
          ["image/png", "image/jpeg", "image/webp", "image/gif"].includes(
            uploaded.mimeType,
          )
        ) {
          job.preview = URL.createObjectURL(file);
          content.unshift({
            type: "image",
            image: job.preview,
            filename: uploaded.filename,
          });
        }
        yield {
          ...pending,
          name: uploaded.filename,
          contentType: uploaded.mimeType,
          content,
          status: { type: "requires-action", reason: "composer-send" },
        };
      } catch (error) {
        if (job.id) await options.api.remove(job.id).catch(() => {});
        cleanup(id);
        if (controller.signal.aborted) {
          yield {
            ...pending,
            status: {
              type: "incomplete",
              reason: "upload-paused",
              message: "附件上传已取消，请移除后重试。",
            },
          };
          return;
        }
        yield {
          ...pending,
          status: {
            type: "incomplete",
            reason: "error",
            message:
              error instanceof AttachmentRequestError
                ? error.message
                : "附件上传失败，请移除后重试。",
          },
        };
      }
    },
    async send(attachment, sendOptions) {
      const job = jobs.get(attachment.id);
      const part = attachment.content?.find(
        (item) => item.type === "file" && item.sourceType === "id",
      );
      if (part?.type !== "file" || (job && owner() !== job.owner))
        throw new AttachmentRequestError("attachmentNotReady");
      const view = await options.api.metadata(part.data, sendOptions?.signal);
      if (
        view.scope.threadId !== runtime().threads.mainItem.getState().remoteId
      )
        throw new AttachmentRequestError("threadChanged");
      await options.api.seal(part.data, sendOptions?.signal);
      cleanup(attachment.id);
      return { ...attachment, status: { type: "complete" }, content: [part] };
    },
    async remove(attachment) {
      const job = jobs.get(attachment.id);
      job?.controller.abort();
      if (job?.id) await options.api.remove(job.id).catch(() => {});
      cleanup(attachment.id);
    },
  };
  return {
    adapter,
    bindRuntime: (current: AssistantRuntime) => {
      boundRuntime = current;
    },
    captureInput,
    addFiles: (files: File[]) => {
      captureInput();
      const composer = runtime().threads.getById(owner()).composer;
      for (const file of files)
        void composer.addAttachment(file).catch(() => {});
    },
    abortPending: () => {
      for (const job of jobs.values())
        if (job.owner !== owner()) job.controller.abort();
    },
    dispose: () => {
      for (const [id, job] of jobs) {
        job.controller.abort();
        cleanup(id);
      }
    },
  };
}
