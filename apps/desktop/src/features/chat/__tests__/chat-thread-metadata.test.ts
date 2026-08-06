import type { Thread } from "@langchain/langgraph-sdk";
import { describe, expect, test } from "vitest";

import {
  titleFromMessages,
  toRemoteChatThread,
} from "@/features/chat/api/chat-thread-metadata";
import type { ThreadMessage } from "@assistant-ui/react";

const legacyThread: Thread = {
  thread_id: "thread-1",
  created_at: "2026-08-04T00:00:00Z",
  updated_at: "2026-08-04T01:02:03Z",
  state_updated_at: "2026-08-04T01:02:03Z",
  metadata: { owner: "local" },
  status: "idle",
  values: {},
  interrupts: {},
};

function userMessage(text: string): ThreadMessage {
  return {
    id: "message-1",
    createdAt: new Date("2026-08-04T01:00:00Z"),
    role: "user",
    content: [{ type: "text", text }],
    attachments: [],
    metadata: { custom: {} },
  };
}

describe("chat thread metadata", () => {
  test("maps legacy threads as regular without inventing a title", () => {
    expect(toRemoteChatThread(legacyThread)).toMatchObject({
      status: "regular",
      remoteId: "thread-1",
      externalId: "thread-1",
      title: undefined,
    });
  });

  test("maps an archived OpenDesign flag and ignores invalid timestamps", () => {
    expect(
      toRemoteChatThread({
        ...legacyThread,
        state_updated_at: "not-a-timestamp",
        updated_at: "also-not-a-timestamp",
        metadata: {
          opendesign_archived: true,
          opendesign_title: "结构方案",
        },
      }),
    ).toMatchObject({
      status: "archived",
      title: "结构方案",
      lastMessageAt: undefined,
    });
  });

  test("derives a deterministic chat title from the first user text", () => {
    expect(
      titleFromMessages([userMessage("  为钢结构平台生成   初步设计说明  ")]),
    ).toBe("为钢结构平台生成 初步设计说明");
  });

  test("uses the chat-title fallback when no user text exists", () => {
    expect(titleFromMessages([])).toBe("新对话");
  });
});
