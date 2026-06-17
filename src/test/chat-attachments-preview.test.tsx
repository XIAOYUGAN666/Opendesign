import { describe, expect, it, vi } from "vitest";

import { createOpenDesignAttachmentAdapter } from "../features/chat/features/attachments/OpenDesignAttachmentAdapter";

describe("assistant-ui message attachments", () => {
  it("sends uploaded files as assistant-ui file parts without legacy additional_kwargs", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({
      attachment_id: "att-file",
      thread_id: "thread-a",
      filename: "notes.pdf",
      mime_type: "application/pdf",
      size_bytes: 2048,
      url: "/api/attachments/att-file",
      virtual_path: "/attachments/att-file/notes.pdf",
    })));
    const adapter = createOpenDesignAttachmentAdapter({
      threadId: "thread-a",
      fetchImpl: fetchMock as typeof fetch,
    });

    const pending = await adapter.add({
      file: new File(["%PDF"], "notes.pdf", { type: "application/pdf" }),
    });
    const complete = await adapter.send(pending);

    expect(complete.content).toEqual([{
      type: "file",
      data: "/api/attachments/att-file",
      mimeType: "application/pdf",
      filename: "notes.pdf",
    }]);
    expect(complete).not.toHaveProperty("additional_kwargs");
    expect(complete.metadata).toEqual({
      attachment_id: "att-file",
      filename: "notes.pdf",
      virtual_path: "/attachments/att-file/notes.pdf",
    });
  });
});
