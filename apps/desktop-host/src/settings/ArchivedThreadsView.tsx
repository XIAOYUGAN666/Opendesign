import { useState, type FC } from "react";
import {
  ThreadListItemPrimitive,
  ThreadListPrimitive,
  useAuiState,
} from "@assistant-ui/react";
import { ArchiveRestoreIcon, TrashIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useThreadListPagination } from "@/assistant/threadListPagination";
import { useThreadActions } from "@/components/assistant-ui/thread-action-dialogs";

export function formatArchivedThreadDate(date: Date | undefined): string {
  if (!date) return "暂无消息";
  return new Intl.DateTimeFormat("zh-CN", {
    day: "numeric",
    hour: "2-digit",
    hour12: false,
    minute: "2-digit",
    month: "long",
    year: "numeric",
  }).format(date);
}

export function ArchivedThreadsView() {
  const actions = useThreadActions();
  const threadIds = useAuiState((state) => state.threads.archivedThreadIds);
  const isLoading = useAuiState((state) => state.threads.isLoading);
  const { isLoadingMore, showMore, showNextPage, visibleIndices } =
    useThreadListPagination({ archived: true });

  return (
    <section
      aria-labelledby="archived-tasks-heading"
      className="mx-auto w-full max-w-[800px] p-6 sm:p-8"
    >
      <header className="pr-10">
        <h2 id="archived-tasks-heading" className="text-lg font-semibold tracking-tight">
          已归档任务
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          已归档的历史会话会保留在这里，随时可以恢复。
        </p>
      </header>

      <ThreadListPrimitive.Root className="mt-6 overflow-hidden rounded-2xl border bg-card">
        {isLoading ? <ArchivedThreadsSkeleton /> : null}
        {!isLoading && visibleIndices.length === 0 && !showMore ? (
          <p className="px-5 py-8 text-center text-sm text-muted-foreground">
            暂无已归档任务
          </p>
        ) : null}
        {!isLoading
          ? visibleIndices.map((index) => (
              <ThreadListPrimitive.ItemByIndex
                key={threadIds[index]}
                index={index}
                archived
                components={{
                  ThreadListItem: () => <ArchivedThreadRow actions={actions} />,
                }}
              />
            ))
          : null}
        {showMore ? (
          <div className="border-t p-2">
            <Button
              type="button"
              variant="ghost"
              disabled={isLoadingMore}
              onClick={showNextPage}
              className="h-8 w-full justify-start px-3 text-xs font-normal text-muted-foreground/70 hover:text-muted-foreground"
            >
              {isLoadingMore ? "加载中…" : "展开显示"}
            </Button>
          </div>
        ) : null}
      </ThreadListPrimitive.Root>
      {actions.dialogs}
    </section>
  );
}

const ArchivedThreadsSkeleton: FC = () => (
  <div className="divide-y">
    {Array.from({ length: 3 }, (_, index) => (
      <div key={index} className="h-[72px] animate-pulse bg-muted/30" />
    ))}
  </div>
);

const ArchivedThreadRow: FC<{
  actions: ReturnType<typeof useThreadActions>;
}> = ({ actions }) => {
  const threadId = useAuiState((state) => state.threadListItem.id);
  const title = useAuiState((state) => state.threadListItem.title) ?? "New Chat";
  const lastMessageAt = useAuiState(
    (state) => state.threadListItem.lastMessageAt,
  );
  const [isRestoring, setIsRestoring] = useState(false);

  const unarchive = async () => {
    if (isRestoring) return;
    setIsRestoring(true);
    try {
      await actions.unarchive(threadId);
    } finally {
      setIsRestoring(false);
    }
  };

  return (
    <ThreadListItemPrimitive.Root className="flex min-h-[72px] items-center gap-3 border-b px-4 last:border-b-0 sm:px-5">
      <div className="min-w-0 flex-1 py-3">
        <p className="truncate text-sm font-medium">{title}</p>
        <p className="mt-1 text-xs text-muted-foreground">
          {formatArchivedThreadDate(lastMessageAt)}
        </p>
      </div>
      <Button
        type="button"
        variant="ghost"
        size="icon"
        aria-label={`删除${title}`}
        onClick={() => actions.requestDelete({ id: threadId, title })}
        className="size-8 text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
      >
        <TrashIcon className="size-4" aria-hidden="true" />
      </Button>
      <Button
        type="button"
        variant="secondary"
        size="sm"
        disabled={isRestoring}
        onClick={() => void unarchive()}
        className="shrink-0"
      >
        <ArchiveRestoreIcon className="size-4" aria-hidden="true" />
        取消归档
      </Button>
    </ThreadListItemPrimitive.Root>
  );
};
