import { describe, expect, it, vi } from "vitest";

import { createOpenDesignAttachmentAdapter } from "../features/chat/features/attachments/OpenDesignAttachmentAdapter";

describe("OpenDesignAttachmentAdapter", () => {
  it("uploads and sends an image as an assistant-ui complete attachment", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({
      attachment_id: "att-1",
      thread_id: "thread-a",
      filename: "beam.png",
      mime_type: "image/png",
      size_bytes: 3,
      url: "/api/attachments/att-1",
      virtual_path: "/attachments/att-1/beam.png",
    })));
    const adapter = createOpenDesignAttachmentAdapter({
      threadId: "thread-a",
      fetchImpl: fetchMock as typeof fetch,
    });

    const file = new File(["png"], "beam.png", { type: "image/png" });
    const added = await adapter.add({ file });
    const sent = await adapter.send(added);

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/attachments",
      expect.objectContaining({ method: "POST" }),
    );
    expect(added).toEqual(expect.objectContaining({
      id: "att-1",
      name: "beam.png",
      status: { type: "requires-action", reason: "composer-send" },
    }));
    expect(sent).toEqual(expect.objectContaining({
      id: "att-1",
      name: "beam.png",
      status: { type: "complete" },
      content: [{
        type: "image",
        image: "/api/attachments/att-1",
        filename: "beam.png",
      }],
      metadata: {
        attachment_id: "att-1",
        filename: "beam.png",
        virtual_path: "/attachments/att-1/beam.png",
      },
    }));
  });
});
