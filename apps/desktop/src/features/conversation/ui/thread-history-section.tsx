import {
  ThreadListItemPrimitive,
  ThreadListPrimitive,
} from "@assistant-ui/react";

import { Button } from "@/components/ui/button";
import { useOptionalConversationAvailability } from "@/features/conversation/runtime/conversation-availability";

function ConversationThreadItem() {
  return (
    <ThreadListItemPrimitive.Root className="group flex min-w-0 rounded-lg px-2 py-1 hover:bg-surface-subtle data-[active=true]:bg-surface-subtle">
      <ThreadListItemPrimitive.Trigger className="min-w-0 flex-1 truncate rounded px-2 py-1 text-left text-sm outline-none focus-visible:ring-2 focus-visible:ring-focus-ring">
        <ThreadListItemPrimitive.Title fallback="新对话" />
      </ThreadListItemPrimitive.Trigger>
    </ThreadListItemPrimitive.Root>
  );
}

export function ThreadHistorySection() {
  const availability = useOptionalConversationAvailability();

  if (!availability || availability.status === "unavailable") {
    return (
      <section
        aria-label="对话历史"
        className="px-4 py-3 text-xs text-content-muted"
      >
        对话历史将在 Agent Server 就绪后显示
      </section>
    );
  }

  return (
    <ThreadListPrimitive.Root
      render={<nav aria-label="对话历史" className="flex min-h-0 flex-col" />}
    >
      <section
        aria-label="线程历史"
        className="min-h-0 flex-1 overflow-y-auto p-2"
      >
        <h2 className="px-2 py-2 text-xs font-medium text-content-muted">
          线程历史
        </h2>
        <ThreadListPrimitive.Items>
          {() => <ConversationThreadItem />}
        </ThreadListPrimitive.Items>
        <ThreadListPrimitive.LoadMore
          render={<Button className="mt-2 w-full" size="sm" variant="ghost" />}
        >
          加载更多
        </ThreadListPrimitive.LoadMore>
      </section>
    </ThreadListPrimitive.Root>
  );
}
