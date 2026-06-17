import { describe, expect, it, vi } from "vitest";

import { deleteAttachment, uploadAttachment } from "../features/chat/features/attachments/api";

describe("assistant-ui attachment API", () => {
  it("uploads through the backend attachment endpoint expected by the adapter", async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) => new Response(JSON.stringify({
      attachment_id: "att-1",
      thread_id: "thread-a",
      filename: "diagram.png",
      mime_type: "image/png",
      size_bytes: 1024,
      url: "/api/attachments/att-1",
      virtual_path: "/attachments/att-1/diagram.png",
    })));
    const file = new File(["png"], "diagram.png", { type: "image/png" });

    await expect(uploadAttachment({
      threadId: "thread-a",
      file,
      fetchImpl: fetchMock as typeof fetch,
    })).resolves.toEqual(expect.objectContaining({
      attachment_id: "att-1",
      virtual_path: "/attachments/att-1/diagram.png",
    }));

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/attachments",
      expect.objectContaining({ method: "POST", body: expect.any(FormData) }),
    );
    const form = fetchMock.mock.calls[0]?.[1]?.body as FormData;
    expect(form.get("thread_id")).toBe("thread-a");
    expect(form.get("file")).toBe(file);
  });

  it("deletes uploaded attachments through the backend endpoint", async () => {
    const fetchMock = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) =>
      new Response(null, { status: 204 }),
    );

    await deleteAttachment({
      attachmentId: "att-1",
      fetchImpl: fetchMock as typeof fetch,
    });

    expect(fetchMock).toHaveBeenCalledWith("/api/attachments/att-1", { method: "DELETE" });
  });
});
