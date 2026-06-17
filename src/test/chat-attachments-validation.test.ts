import { describe, expect, it, vi } from "vitest";

import { createOpenDesignAttachmentAdapter } from "../features/chat/features/attachments/OpenDesignAttachmentAdapter";

describe("assistant-ui attachment validation boundary", () => {
  it("declares accepted attachment MIME types on the assistant-ui adapter", () => {
    const adapter = createOpenDesignAttachmentAdapter({ threadId: "thread-a" });

    expect(adapter.accept).toContain("image/png");
    expect(adapter.accept).toContain("application/pdf");
    expect(adapter.accept).toContain("text/markdown");
  });

  it("surfaces backend upload rejection instead of using a frontend draft validator", async () => {
    const fetchMock = vi.fn(async () => new Response("bad type", { status: 415 }));
    const adapter = createOpenDesignAttachmentAdapter({
      threadId: "thread-a",
      fetchImpl: fetchMock as typeof fetch,
    });

    await expect(
      adapter.add({
        file: new File(["bad"], "tool.exe", { type: "application/octet-stream" }),
      }),
    ).rejects.toThrow("Attachment upload failed: 415");
  });
});
