import type { AssistantRuntime, PendingAttachment } from "@assistant-ui/react";
import { createChatAttachmentAdapter } from "@/features/attachments/hooks/use-chat-attachment-adapter";
import type { AttachmentsClient } from "@/features/attachments/public/attachments-client";
import type { AttachmentControlClient } from "@/features/attachments/control/attachments-client";

function fixture() {
  let owner = "thread-a";
  const remoteId = "cda6e81f-e04b-41e0-980e-46059123a8aa";
  const id = "105a19c3-9381-4fb3-b42a-506f34070142";
  const view = {
    id,
    filename: "data.txt",
    mimeType: "text/plain",
    scope: { threadId: remoteId },
  };
  const api = {
    policy: jest.fn().mockResolvedValue({
      maxFileBytes: 100,
      maxFilesPerMessage: 10,
      maxMessageBytes: 100,
    }),
    upload: jest.fn().mockResolvedValue(view),
    metadata: jest.fn().mockResolvedValue(view),
    seal: jest.fn().mockResolvedValue(view),
    remove: jest.fn().mockResolvedValue(undefined),
  };
  const control = { createUpload: jest.fn().mockResolvedValue(view) };
  const runtime = {
    threads: {
      getState: () => ({ mainThreadId: owner }),
      getItemById: () => ({ initialize: async () => ({ remoteId }) }),
      mainItem: { getState: () => ({ remoteId }) },
    },
  };
  const controller = createChatAttachmentAdapter({
    api: api as unknown as AttachmentsClient,
    control: control as unknown as AttachmentControlClient,
    runtime: () => runtime as unknown as AssistantRuntime,
  });
  return {
    controller,
    api,
    control,
    switchThread: () => {
      owner = "thread-b";
    },
  };
}

test("official adapter uploads once and repeat send reuses sealed ID", async () => {
  const { controller, api } = fixture();
  controller.captureInput();
  const result: PendingAttachment[] = [];
  const generator = controller.adapter.add({
    file: new File(["hello"], "data.txt", { type: "text/plain" }),
  });
  if (!(Symbol.asyncIterator in generator))
    throw new Error("Expected progress iterator");
  for await (const value of generator) result.push(value);
  expect(result.map((item) => item.status.type)).toEqual([
    "running",
    "requires-action",
  ]);
  const first = await controller.adapter.send(result[1]!);
  const retry = await controller.adapter.send(result[1]!);
  expect(first.content).toEqual(retry.content);
  expect(first.content[0]).toMatchObject({ type: "file", sourceType: "id" });
  expect(api.upload).toHaveBeenCalledTimes(1);
  await controller.adapter.remove(first);
  expect(api.remove).not.toHaveBeenCalled();
});

test("picker result cannot switch its owner while native dialog is open", async () => {
  const { controller, switchThread, control } = fixture();
  controller.captureInput();
  switchThread();
  const run = async () => {
    const generator = controller.adapter.add({
      file: new File(["a"], "a.txt"),
    });
    if (Symbol.asyncIterator in generator)
      for await (const value of generator) {
        expect(value).toBeDefined();
      }
  };
  await expect(run()).rejects.toThrow("threadChanged");
  expect(control.createUpload).not.toHaveBeenCalled();
});

test("actual bytes budget rejects before registering an upload", async () => {
  const { controller, control } = fixture();
  const result: PendingAttachment[] = [];
  const generator = controller.adapter.add({
    file: new File(["x".repeat(101)], "large.txt"),
  });
  if (Symbol.asyncIterator in generator)
    for await (const value of generator) result.push(value);
  expect(result.at(-1)?.status).toMatchObject({
    type: "incomplete",
    reason: "error",
  });
  expect(control.createUpload).not.toHaveBeenCalled();
});

test("switching threads during upload cancels and releases the pending original", async () => {
  const { controller, switchThread, api } = fixture();
  let uploadStarted!: () => void;
  const started = new Promise<void>((resolve) => {
    uploadStarted = resolve;
  });
  api.upload.mockImplementation(
    (_id, _file, options) =>
      new Promise((_resolve, reject) => {
        options.signal.addEventListener(
          "abort",
          () => reject(options.signal.reason),
          { once: true },
        );
        uploadStarted();
      }),
  );
  const results: PendingAttachment[] = [];
  const run = (async () => {
    const generator = controller.adapter.add({
      file: new File(["hello"], "data.txt"),
    });
    if (Symbol.asyncIterator in generator)
      for await (const value of generator) results.push(value);
  })();
  await started;
  switchThread();
  controller.abortPending();
  await run;
  expect(results.at(-1)?.status).toMatchObject({
    type: "incomplete",
    reason: "upload-paused",
  });
  expect(api.remove).toHaveBeenCalledTimes(1);
  expect(api.seal).not.toHaveBeenCalled();
});

test("byte progress stays running until the server finalizes the original", async () => {
  const { controller, api } = fixture();
  const view = await api.metadata();
  let onProgress!: (progress: number) => void;
  let finish!: (value: typeof view) => void;
  let start!: () => void;
  const started = new Promise<void>((resolve) => {
    start = resolve;
  });
  api.upload.mockImplementation(
    (_id, _file, options) =>
      new Promise((resolve) => {
        onProgress = options.onProgress;
        finish = resolve;
        start();
      }),
  );
  const generator = controller.adapter.add({
    file: new File(["hello"], "data.txt"),
  });
  if (!(Symbol.asyncIterator in generator))
    throw new Error("Expected progress iterator");
  const iterator = generator[Symbol.asyncIterator]();
  await iterator.next();
  const next = iterator.next();
  await started;
  onProgress(0.5);
  const half = await next;
  if (half.done) throw new Error("Progress iterator ended early");
  expect(half.value.status).toMatchObject({
    type: "running",
    progress: 0.5,
  });
  const finalizing = iterator.next();
  onProgress(1);
  const uploaded = await finalizing;
  if (uploaded.done) throw new Error("Progress iterator ended before finalize");
  expect(uploaded.value.status).toMatchObject({
    type: "running",
    progress: 1,
  });
  const ready = iterator.next();
  finish(view);
  const finalized = await ready;
  if (finalized.done) throw new Error("Missing finalized attachment");
  expect(finalized.value.status.type).toBe("requires-action");
});
