import { describe, expect, it } from "vitest";
import {
  THREAD_TITLE_MAX_LENGTH,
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
});
