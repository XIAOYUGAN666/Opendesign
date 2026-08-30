import type { ThreadMessage } from "@assistant-ui/react";
import { describe, expect, test } from "vitest";

import {
  titleFromMessages,
  toConversationMetadataPatch,
  toRemoteConversationThread,
} from "@/features/conversation/api/thread-metadata";

function message(
  role: ThreadMessage["role"],
  content: ThreadMessage["content"],
): ThreadMessage {
  return {
    id: `${role}-message`,
    createdAt: new Date("2026-08-30T00:00:00Z"),
    role,
    content,
    attachments: [],
    metadata: { custom: {} },
  } as ThreadMessage;
}

function userText(text: string) {
  return message("user", [{ type: "text", text }]);
}

describe("conversation thread metadata", () => {
  test("uses the first non-empty user text and normalizes it to one line", () => {
    expect(
      titleFromMessages([
        message("assistant", [{ type: "text", text: "忽略助手文本" }]),
        userText(" \n  为钢结构平台生成\t初步设计说明  "),
        userText("忽略后续文本"),
      ]),
    ).toBe("为钢结构平台生成 初步设计说明");
  });

  test("falls back when there is no non-empty user text", () => {
    expect(titleFromMessages([])).toBe("新对话");
    expect(titleFromMessages([userText(" \n\t ")])).toBe("新对话");
  });

  test("keeps exactly 48 graphemes without an ellipsis", () => {
    expect(titleFromMessages([userText("设".repeat(48))])).toBe(
      "设".repeat(48),
    );
  });

  test("truncates 49 graphemes after the first 48", () => {
    expect(titleFromMessages([userText("计".repeat(49))])).toBe(
      `${"计".repeat(48)}…`,
    );
  });

  test("never splits a family emoji or a combining-mark grapheme", () => {
    const family = "👨‍👩‍👧‍👦";
    const combining = "e\u0301";

    expect(titleFromMessages([userText(`${"界".repeat(47)}${family}末`)])).toBe(
      `${"界".repeat(47)}${family}…`,
    );
    expect(
      titleFromMessages([userText(`${"界".repeat(47)}${combining}末`)]),
    ).toBe(`${"界".repeat(47)}${combining}…`);
  });

  test("validates an Agent Server thread before projecting safe metadata", () => {
    expect(
      toRemoteConversationThread({
        thread_id: "thread-1",
        created_at: "2026-08-30T00:00:00Z",
        updated_at: "2026-08-30T01:00:00Z",
        state_updated_at: "2026-08-30T02:00:00Z",
        metadata: {
          opendesign_title: "结构方案",
          opendesign_archived: true,
          private_value: "not projected",
        },
        status: "idle",
        values: {},
        interrupts: {},
      }),
    ).toEqual({
      status: "archived",
      remoteId: "thread-1",
      externalId: "thread-1",
      title: "结构方案",
      lastMessageAt: new Date("2026-08-30T02:00:00Z"),
    });

    expect(() =>
      toRemoteConversationThread({ thread_id: "../unsafe" }),
    ).toThrow("Agent Server returned an invalid conversation.");
    expect(() => toRemoteConversationThread({ thread_id: 123 })).toThrow(
      "Agent Server returned an invalid conversation.",
    );
  });

  test("requires protocol fields to be payload-owned properties", () => {
    const inheritedThreadId = Object.create({
      thread_id: "inherited-id",
      metadata: {},
    }) as unknown;
    const inheritedMetadata = Object.create({
      metadata: { opendesign_title: "inherited-title" },
    }) as Record<string, unknown>;
    inheritedMetadata.thread_id = "thread-with-inherited-metadata";

    expect(() => toRemoteConversationThread(inheritedThreadId)).toThrow(
      "Agent Server returned an invalid conversation.",
    );
    expect(() => toRemoteConversationThread(inheritedMetadata)).toThrow(
      "Agent Server returned an invalid conversation.",
    );
    expect(() =>
      toRemoteConversationThread({ thread_id: "missing-metadata" }),
    ).toThrow("Agent Server returned an invalid conversation.");

    const metadataWithInheritedFields = Object.create({
      opendesign_title: "inherited-title",
      opendesign_archived: true,
    }) as Record<string, unknown>;
    expect(
      toRemoteConversationThread({
        thread_id: "thread-with-owned-metadata",
        metadata: metadataWithInheritedFields,
      }),
    ).toMatchObject({
      status: "regular",
      title: undefined,
    });
  });

  test("preserves unknown metadata fields while applying owned fields", () => {
    expect(
      toConversationMetadataPatch(
        { owner: "local", nested: { keep: true } },
        { opendesign_title: "结构方案" },
      ),
    ).toEqual({
      owner: "local",
      nested: { keep: true },
      opendesign_title: "结构方案",
    });
  });
});
