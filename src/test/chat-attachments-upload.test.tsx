import { afterEach, describe, expect, it, vi } from "vitest";

import { uploadAttachment } from "../features/chat/extensions/attachments/api";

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
        loaded: 25,
        total: 100,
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
      onProgress,
    });

    expect(MockXMLHttpRequest.instances).toHaveLength(1);
    expect(MockXMLHttpRequest.instances[0].method).toBe("POST");
    expect(MockXMLHttpRequest.instances[0].url).toBe(
      "http://127.0.0.1:2024/api/threads/thread-a/attachments",
    );
    expect(MockXMLHttpRequest.instances[0].requestBody).toBeInstanceOf(FormData);
    expect((MockXMLHttpRequest.instances[0].requestBody as FormData).get("file")).toBe(attachmentFile);
    expect(onProgress).toHaveBeenCalledWith(25);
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
      }),
    ).rejects.toThrow("Attachment upload failed due to a network error.");
  });
});
