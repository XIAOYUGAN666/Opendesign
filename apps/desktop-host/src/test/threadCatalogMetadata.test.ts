import { describe, expect, it } from "vitest";
import type { ThreadMessage } from "@assistant-ui/react";
import {
  deriveThreadTitle,
  readThreadCatalogCustom,
  readThreadCatalogTitle,
  readThreadIsArchived,
  THREAD_ARCHIVED_METADATA_KEY,
  THREAD_CUSTOM_METADATA_KEY,
  THREAD_TITLE_MAX_LENGTH,
  THREAD_TITLE_METADATA_KEY,
  isThreadUnread,
  withThreadUnread,
} from "@/assistant/threadCatalogMetadata";

describe("thread catalog metadata", () => {
  it("adds the unread flag without replacing model or web-search preferences", () => {
    const custom = withThreadUnread(
      {
        last_model: "openai:gpt-5.4-mini-2026-03-17",
        web_search_enabled: true,
      },
      true,
    );

    expect(custom).toEqual({
      is_unread: true,
      last_model: "openai:gpt-5.4-mini-2026-03-17",
      web_search_enabled: true,
    });
    expect(isThreadUnread(custom)).toBe(true);
  });

  it("removes only the unread flag when the thread is opened", () => {
    const custom = withThreadUnread(
      {
        is_unread: true,
        last_model: "deepseek:deepseek-v4-pro",
        web_search_enabled: false,
      },
      false,
    );

    expect(custom).toEqual({
      last_model: "deepseek:deepseek-v4-pro",
      web_search_enabled: false,
    });
    expect(isThreadUnread(custom)).toBe(false);
  });

  it("uses one shared 64-character title limit", () => {
    expect(THREAD_TITLE_MAX_LENGTH).toBe(64);
  });

  it("reads only valid OpenDesign catalog metadata", () => {
    const metadata = {
      [THREAD_TITLE_METADATA_KEY]: "桥梁验算",
      [THREAD_ARCHIVED_METADATA_KEY]: true,
      [THREAD_CUSTOM_METADATA_KEY]: { is_unread: true },
      foreign_key: "preserve-on-server",
    };

    expect(readThreadCatalogTitle(metadata)).toBe("桥梁验算");
    expect(readThreadIsArchived(metadata)).toBe(true);
    expect(readThreadCatalogCustom(metadata)).toEqual({ is_unread: true });
    expect(
      readThreadCatalogCustom({ [THREAD_CUSTOM_METADATA_KEY]: ["invalid"] }),
    ).toBeUndefined();
  });

  it("derives a deterministic title from the first visible user text", () => {
    const maxTitle = "x".repeat(THREAD_TITLE_MAX_LENGTH);
    const messages = [
      {
        id: "user-empty",
        role: "user",
        createdAt: new Date("2026-07-31T00:00:00Z"),
        status: { type: "complete", reason: "stop" },
        content: [{ type: "text", text: "  \n\t " }],
        metadata: { custom: {} },
      },
      {
        id: "assistant-1",
        role: "assistant",
        createdAt: new Date("2026-07-31T00:00:01Z"),
        status: { type: "complete", reason: "stop" },
        content: [{ type: "text", text: "assistant text is not a title" }],
        metadata: { custom: {} },
      },
      {
        id: "user-1",
        role: "user",
        createdAt: new Date("2026-07-31T00:00:02Z"),
        status: { type: "complete", reason: "stop" },
        content: [
          { type: "text", text: `  ${maxTitle}\n\nwith remaining text  ` },
        ],
        metadata: { custom: {} },
      },
    ] as ThreadMessage[];

    expect(deriveThreadTitle(messages)).toBe(maxTitle);
    expect(deriveThreadTitle([])).toBe("New Chat");
  });

  it("folds whitespace across multiple visible text parts", () => {
    const messages = [
      {
        id: "user-1",
        role: "user",
        createdAt: new Date("2026-07-31T00:00:00Z"),
        status: { type: "complete", reason: "stop" },
        content: [
          { type: "text", text: "  检查\n\n五个 " },
          { type: "text", text: "  构件名称  " },
        ],
        metadata: { custom: {} },
      },
    ] as ThreadMessage[];

    expect(deriveThreadTitle(messages)).toBe("检查 五个 构件名称");
  });

  it("rejects malformed catalog metadata", () => {
    expect(readThreadCatalogTitle({ [THREAD_TITLE_METADATA_KEY]: "  " })).toBeUndefined();
    expect(readThreadIsArchived({ [THREAD_ARCHIVED_METADATA_KEY]: "true" })).toBe(false);
    expect(readThreadCatalogCustom({ [THREAD_CUSTOM_METADATA_KEY]: null })).toBeUndefined();
  });
});
