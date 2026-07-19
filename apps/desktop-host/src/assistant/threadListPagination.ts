import { useEffect, useMemo, useState } from "react";
import { useAssistantRuntime, useAuiState } from "@assistant-ui/react";

export const THREAD_LIST_PAGE_SIZE = 20;

export function nextVisibleThreadCount(visibleCount: number): number {
  return visibleCount + THREAD_LIST_PAGE_SIZE;
}

export function shouldShowMoreThreads({
  hasMore,
  loadedCount,
  visibleCount,
}: {
  hasMore: boolean;
  loadedCount: number;
  visibleCount: number;
}): boolean {
  return hasMore || loadedCount > visibleCount;
}

export function useThreadListPagination({ archived }: { archived?: boolean } = {}) {
  const runtime = useAssistantRuntime();
  const threadIds = useAuiState((state) =>
    archived ? state.threads.archivedThreadIds : state.threads.threadIds,
  );
  const threadItems = useAuiState((state) => state.threads.threadItems);
  const hasMore = useAuiState((state) => state.threads.hasMore);
  const isLoadingMore = useAuiState((state) => state.threads.isLoadingMore);
  const [visibleCount, setVisibleCount] = useState(THREAD_LIST_PAGE_SIZE);

  const visibleIndices = useMemo(() => {
    const itemsById = new Map(threadItems.map((item) => [item.id, item]));
    return threadIds
      .map((threadId, index) => ({
        index,
        lastMessageAt: itemsById.get(threadId)?.lastMessageAt?.getTime() ?? 0,
      }))
      .sort((a, b) => b.lastMessageAt - a.lastMessageAt)
      .slice(0, visibleCount)
      .map(({ index }) => index);
  }, [threadIds, threadItems, visibleCount]);

  useEffect(() => {
    if (
      threadIds.length < visibleCount &&
      hasMore &&
      !isLoadingMore
    ) {
      void runtime.threads.loadMore();
    }
  }, [hasMore, isLoadingMore, runtime.threads, threadIds.length, visibleCount]);

  return {
    isLoadingMore,
    showMore: shouldShowMoreThreads({
      hasMore,
      loadedCount: threadIds.length,
      visibleCount,
    }),
    showNextPage: () => setVisibleCount(nextVisibleThreadCount),
    visibleIndices,
  };
}
