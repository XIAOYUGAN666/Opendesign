import type { BaseMessage } from "@langchain/core/messages";
import { describe, expect, it } from "vitest";

import { messageText, messageTextFromUnknown } from "../features/chat/lib/messages";

function asBaseMessage(message: unknown): BaseMessage {
  return message as BaseMessage;
}

describe("chat message text helpers", () => {
  it("returns string message content unchanged", () => {
    expect(messageText(asBaseMessage({ content: "plain text" }))).toBe("plain text");
  });

  it("joins text, content, string, and primitive array parts", () => {
    const message = asBaseMessage({
      content: [
        { text: "from text" },
        { content: "from content" },
        "from string",
        42,
      ],
    });

    expect(messageText(message)).toBe("from text\nfrom content\nfrom string\n42");
  });

  it("keeps unknown message normalization aligned with BaseMessage normalization", () => {
    const message = {
      content: [
        { text: "alpha" },
        { content: "beta" },
        "gamma",
        true,
      ],
    };

    expect(messageTextFromUnknown(message)).toBe(messageText(asBaseMessage(message)));
  });

  it("does not stringify object parts without text content", () => {
    const message = asBaseMessage({
      content: [
        { type: "image_url", image_url: { url: "https://example.test/image.png" } },
        { metadata: { ignored: true } },
      ],
    });

    expect(messageText(message)).toBe("");
  });
});
