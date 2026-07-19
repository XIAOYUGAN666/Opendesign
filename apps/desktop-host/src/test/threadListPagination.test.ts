import { describe, expect, it } from "vitest";
import {
  THREAD_LIST_PAGE_SIZE,
  nextVisibleThreadCount,
  shouldShowMoreThreads,
} from "@/assistant/threadListPagination";

describe("thread list pagination", () => {
  it("starts with twenty rows and grows by twenty rows", () => {
    expect(THREAD_LIST_PAGE_SIZE).toBe(20);
    expect(nextVisibleThreadCount(THREAD_LIST_PAGE_SIZE)).toBe(40);
  });

  it("keeps the expand control while unloaded catalog pages may contain rows", () => {
    expect(
      shouldShowMoreThreads({
        hasMore: true,
        loadedCount: 20,
        visibleCount: 20,
      }),
    ).toBe(true);
    expect(
      shouldShowMoreThreads({
        hasMore: false,
        loadedCount: 20,
        visibleCount: 20,
      }),
    ).toBe(false);
    expect(
      shouldShowMoreThreads({
        hasMore: false,
        loadedCount: 21,
        visibleCount: 20,
      }),
    ).toBe(true);
  });
});
