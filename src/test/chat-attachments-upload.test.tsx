import { afterEach, describe, expect, it, vi } from "vitest";

import { uploadAttachment } from "../features/chat/extensions/attachments/api";

class MockUploadTarget {
  onprogress: ((event: ProgressEvent) => void) | null = null;
}

class MockXMLHttpRequest {
  static instances: MockXMLHttpRequest[] = [];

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
    this.status = 201;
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
  });

  it("posts the file to the thread attachments endpoint and reports upload progress", async () => {
    vi.stubGlobal("XMLHttpRequest", MockXMLHttpRequest);
    const onProgress = vi.fn();

    const record = await uploadAttachment({
      apiUrl: "http://127.0.0.1:2024",
      threadId: "thread-a",
      file: new File(["file"], "diagram.png", { type: "image/png" }),
      onProgress,
    });

    expect(MockXMLHttpRequest.instances).toHaveLength(1);
    expect(MockXMLHttpRequest.instances[0].method).toBe("POST");
    expect(MockXMLHttpRequest.instances[0].url).toBe(
      "http://127.0.0.1:2024/api/threads/thread-a/attachments",
    );
    expect(MockXMLHttpRequest.instances[0].requestBody).toBeInstanceOf(FormData);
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
});
