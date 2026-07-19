import { Button, buttonInteractionClasses } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useThreadListPagination } from "@/assistant/threadListPagination";
import { isThreadUnread } from "@/assistant/threadCatalogMetadata";
import { cn } from "@/lib/utils";
import {
  AuiIf,
  ThreadListItemMorePrimitive,
  ThreadListItemPrimitive,
  ThreadListPrimitive,
  useAuiState,
} from "@assistant-ui/react";
import {
  ArchiveIcon,
  MailIcon,
  MailOpenIcon,
  MoreHorizontalIcon,
  PencilIcon,
  TrashIcon,
} from "lucide-react";
import { type FC } from "react";
import { useThreadActions } from "./thread-action-dialogs";

export const ThreadList: FC<{
  onCurrentThreadRemoved?: (threadId: string) => void;
  onSelectThread?: (threadId: string) => void;
}> = ({ onCurrentThreadRemoved, onSelectThread }) => {
  const actions = useThreadActions({ onCurrentThreadRemoved });

  return (
    <ThreadListPrimitive.Root className="aui-root aui-thread-list-root flex flex-col gap-0.5">
      <AuiIf condition={(state) => state.threads.isLoading}>
        <ThreadListSkeleton />
      </AuiIf>
      <AuiIf condition={(state) => !state.threads.isLoading}>
        <ThreadListItems actions={actions} onSelectThread={onSelectThread} />
      </AuiIf>
      {actions.dialogs}
    </ThreadListPrimitive.Root>
  );
};

const ThreadListItems: FC<{
  actions: ReturnType<typeof useThreadActions>;
  onSelectThread?: (threadId: string) => void;
}> = ({ actions, onSelectThread }) => {
  const threadIds = useAuiState((state) => state.threads.threadIds);
  const { isLoadingMore, showMore, showNextPage, visibleIndices } =
    useThreadListPagination();

  return (
    <>
      {visibleIndices.map((index) => (
        <ThreadListPrimitive.ItemByIndex
          key={threadIds[index]}
          index={index}
          components={{
            ThreadListItem: () => (
              <ThreadListItem actions={actions} onSelectThread={onSelectThread} />
            ),
          }}
        />
      ))}
      {showMore ? (
        <Button
          type="button"
          variant="ghost"
          disabled={isLoadingMore}
          onClick={showNextPage}
          className="mt-1 h-8 justify-start px-2.5 text-xs font-normal text-muted-foreground/70 hover:text-muted-foreground"
        >
          {isLoadingMore ? "加载中…" : "展开显示"}
        </Button>
      ) : null}
    </>
  );
};

const ThreadListSkeleton: FC = () => {
  return (
    <div className="flex flex-col gap-0.5">
      {Array.from({ length: 5 }, (_, index) => (
        <div
          key={index}
          role="status"
          aria-label="Loading threads"
          className="aui-thread-list-skeleton-wrapper flex h-8 items-center px-2.5"
        >
          <Skeleton className="aui-thread-list-skeleton h-3.5 w-full" />
        </div>
      ))}
    </div>
  );
};

const ThreadListItem: FC<{
  actions: ReturnType<typeof useThreadActions>;
  onSelectThread?: (threadId: string) => void;
}> = ({ actions, onSelectThread }) => {
  const threadId = useAuiState((state) => state.threadListItem.id);
  const title = useAuiState((state) => state.threadListItem.title) ?? "New Chat";
  const custom = useAuiState((state) => state.threadListItem.custom);
  const unread = isThreadUnread(custom);

  const selectThread = () => {
    void actions.markRead(threadId).catch(() => undefined);
    onSelectThread?.(threadId);
  };

  return (
    <ThreadListItemPrimitive.Root
      className={cn(
        buttonInteractionClasses,
        "aui-thread-list-item group hover:bg-muted focus-visible:bg-muted data-active:bg-muted relative flex h-8 items-center rounded-md focus-visible:outline-none",
      )}
    >
      <ThreadListItemPrimitive.Trigger
        className="aui-thread-list-item-trigger flex h-full min-w-0 flex-1 items-center px-2.5 pe-9 text-start text-sm"
        onClick={selectThread}
      >
        <span
          className={cn(
            "aui-thread-list-item-title min-w-0 flex-1 truncate",
            unread && "font-semibold",
          )}
        >
          <ThreadListItemPrimitive.Title fallback="New Chat" />
        </span>
      </ThreadListItemPrimitive.Trigger>
      {unread ? (
        <span
          aria-label="未读"
          className="absolute end-3 top-1/2 size-1.5 -translate-y-1/2 rounded-full bg-unread group-hover:hidden group-data-active:hidden group-has-data-[state=open]:hidden"
        />
      ) : null}
      <ThreadListItemMore
        actions={actions}
        threadId={threadId}
        title={title}
        unread={unread}
      />
    </ThreadListItemPrimitive.Root>
  );
};

const ThreadListItemMore: FC<{
  actions: ReturnType<typeof useThreadActions>;
  threadId: string;
  title: string;
  unread: boolean;
}> = ({ actions, threadId, title, unread }) => {
  const menuItemClass =
    "aui-thread-list-item-more-item hover:bg-accent hover:text-accent-foreground focus:bg-accent focus:text-accent-foreground flex cursor-pointer items-center gap-2 rounded-lg px-2.5 py-1.5 text-sm outline-none select-none";

  return (
    <ThreadListItemMorePrimitive.Root>
      <ThreadListItemMorePrimitive.Trigger
        render={
          <Button
            variant="ghost"
            size="icon"
            className="aui-thread-list-item-more data-[state=open]:bg-accent absolute end-1.5 top-1/2 z-10 size-6 -translate-y-1/2 p-0 opacity-0 group-hover:opacity-100 group-data-active:opacity-100 data-[state=open]:opacity-100"
          />
        }
      >
        <MoreHorizontalIcon className="size-3.5" />
        <span className="sr-only">更多操作</span>
      </ThreadListItemMorePrimitive.Trigger>
      <ThreadListItemMorePrimitive.Content
        side="right"
        align="start"
        sideOffset={6}
        className="aui-thread-list-item-more-content bg-popover/95 text-popover-foreground data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95 data-[state=open]:animate-in data-[state=closed]:fade-out-0 data-[state=closed]:zoom-out-95 data-[state=closed]:animate-out data-[side=bottom]:slide-in-from-top-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2 z-50 min-w-36 overflow-hidden rounded-xl border p-1.5 shadow-lg backdrop-blur-sm"
      >
        <ThreadListItemMorePrimitive.Item
          onSelect={() =>
            void (unread ? actions.markRead(threadId) : actions.markUnread(threadId)).catch(
              () => undefined,
            )
          }
          className={menuItemClass}
        >
          {unread ? <MailOpenIcon className="size-4" /> : <MailIcon className="size-4" />}
          {unread ? "标为已读" : "标为未读"}
        </ThreadListItemMorePrimitive.Item>
        <ThreadListItemMorePrimitive.Item
          onSelect={() => actions.openRename({ id: threadId, title })}
          className={menuItemClass}
        >
          <PencilIcon className="size-4" />
          重命名
        </ThreadListItemMorePrimitive.Item>
        <ThreadListItemMorePrimitive.Item
          onSelect={() => void actions.archive(threadId).catch(() => undefined)}
          className={menuItemClass}
        >
          <ArchiveIcon className="size-4" />
          归档
        </ThreadListItemMorePrimitive.Item>
        <ThreadListItemMorePrimitive.Item
          onSelect={() => actions.requestDelete({ id: threadId, title })}
          className={cn(menuItemClass, "text-destructive hover:bg-destructive/10 hover:text-destructive focus:bg-destructive/10 focus:text-destructive")}
        >
          <TrashIcon className="size-4" />
          删除
        </ThreadListItemMorePrimitive.Item>
      </ThreadListItemMorePrimitive.Content>
    </ThreadListItemMorePrimitive.Root>
  );
};
