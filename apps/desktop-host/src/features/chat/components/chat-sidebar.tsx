import { ThreadList } from "@/components/assistant-ui/thread-list";

export function ChatSidebar() {
  return (
    <aside
      aria-label="对话历史"
      className="flex min-h-0 w-72 flex-col border-r bg-card"
    >
      <div className="px-4 py-3 text-sm font-semibold">对话历史</div>
      <ThreadList className="min-h-0 flex-1" />
    </aside>
  );
}
