import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchAttachmentCapabilities, uploadAttachment } from "../features/chat/extensions/attachments/api";

class MockUploadTarget {
  onprogress: ((event: ProgressEvent) => void) | null = null;
}

class MockXMLHttpRequest {
  static instances: MockXMLHttpRequest[] = [];
  static nextStatus = 201;
  static failWithNetworkError = false;

  method = "";
  url = "";
  requestBody: Document | XMLHttpRequestBodyInit | null = null;
  responseText = "";
  status = 0;
  upload = new MockUploadTarget();
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor() {
    MockXMLHttpRequest.instances.push(this);
  }

  open(method: string, url: string) {
    this.method = method;
    this.url = url;
  }

  send(body?: Document | XMLHttpRequestBodyInit | null) {
    this.requestBody = body ?? null;
    this.upload.onprogress?.(
      new ProgressEvent("progress", {
        lengthComputable: true,
        loaded: 1,
        total: 3,
      }),
    );

    if (MockXMLHttpRequest.failWithNetworkError) {
      this.onerror?.();
      return;
    }

    this.status = MockXMLHttpRequest.nextStatus;
    this.responseText = JSON.stringify({
      attachment_id: "att-1",
      thread_id: "thread-a",
      message_id: null,
      original_name: "diagram.png",
      display_name: "diagram.png",
      kind: "image",
      mime_type: "image/png",
      size_bytes: 1024,
      status: "stored",
    });
    this.onload?.();
  }
}

describe("chat attachment upload client", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    MockXMLHttpRequest.instances = [];
    MockXMLHttpRequest.nextStatus = 201;
    MockXMLHttpRequest.failWithNetworkError = false;
  });

  it("posts the file to the thread attachments endpoint and reports upload progress", async () => {
    vi.stubGlobal("XMLHttpRequest", MockXMLHttpRequest);
    const onProgress = vi.fn();
    const attachmentFile = new File(["file"], "diagram.png", { type: "image/png" });

    const record = await uploadAttachment({
      apiUrl: "http://127.0.0.1:2024",
      threadId: "thread-a",
      file: attachmentFile,
      modelId: "openai:gpt-4.1",
      onProgress,
    });

    expect(MockXMLHttpRequest.instances).toHaveLength(1);
    expect(MockXMLHttpRequest.instances[0].method).toBe("POST");
    expect(MockXMLHttpRequest.instances[0].url).toBe(
      "http://127.0.0.1:2024/api/threads/thread-a/attachments",
    );
    expect(MockXMLHttpRequest.instances[0].requestBody).toBeInstanceOf(FormData);
    expect((MockXMLHttpRequest.instances[0].requestBody as FormData).get("file")).toBe(attachmentFile);
    expect((MockXMLHttpRequest.instances[0].requestBody as FormData).get("model_id")).toBe("openai:gpt-4.1");
    expect(onProgress).toHaveBeenCalledWith(33);
    expect(record).toEqual({
      attachment_id: "att-1",
      thread_id: "thread-a",
      message_id: null,
      original_name: "diagram.png",
      display_name: "diagram.png",
      kind: "image",
      mime_type: "image/png",
      size_bytes: 1024,
      status: "stored",
    });
  });

  it("rejects when the server returns a non-2xx status", async () => {
    vi.stubGlobal("XMLHttpRequest", MockXMLHttpRequest);
    MockXMLHttpRequest.nextStatus = 422;

    await expect(
      uploadAttachment({
        apiUrl: "http://127.0.0.1:2024",
        threadId: "thread-a",
        file: new File(["file"], "diagram.png", { type: "image/png" }),
        modelId: "openai:gpt-4.1",
      }),
    ).rejects.toThrow("Attachment upload failed with status 422.");
  });

  it("rejects when the upload fails with a network error", async () => {
    vi.stubGlobal("XMLHttpRequest", MockXMLHttpRequest);
    MockXMLHttpRequest.failWithNetworkError = true;

    await expect(
      uploadAttachment({
        apiUrl: "http://127.0.0.1:2024",
        threadId: "thread-a",
        file: new File(["file"], "diagram.png", { type: "image/png" }),
        modelId: "openai:gpt-4.1",
      }),
    ).rejects.toThrow("Attachment upload failed due to a network error.");
  });

  it("rejects before opening an XHR when model id is blank", async () => {
    vi.stubGlobal("XMLHttpRequest", MockXMLHttpRequest);

    await expect(
      uploadAttachment({
        apiUrl: "http://127.0.0.1:2024",
        threadId: "thread-a",
        file: new File(["file"], "diagram.png", { type: "image/png" }),
        modelId: " ",
      }),
    ).rejects.toThrow("Attachment upload requires a model id.");
    expect(MockXMLHttpRequest.instances).toHaveLength(0);
  });

  it("keeps capabilities closed when the capability response has no usable model", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ models: [] }),
      }),
    );

    await expect(fetchAttachmentCapabilities("http://127.0.0.1:2024")).resolves.toEqual(
      expect.objectContaining({
        supports: { image: false, pdf: false, text: false },
        defaultModel: undefined,
      }),
    );
  });

  it("keeps default capabilities closed when default_model is missing from the response models", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          default_model: "missing:model",
          models: [{ name: "openai:gpt-4.1", image: true, pdf: true, text: true }],
        }),
      }),
    );

    await expect(fetchAttachmentCapabilities("http://127.0.0.1:2024")).resolves.toEqual(
      expect.objectContaining({
        supports: { image: false, pdf: false, text: false },
        defaultModel: undefined,
        supportedModels: ["openai:gpt-4.1"],
      }),
    );
  });
});
