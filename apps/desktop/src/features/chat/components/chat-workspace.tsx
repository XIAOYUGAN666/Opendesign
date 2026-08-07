import { Thread } from "@/components/assistant-ui/thread";

export { ChatSidebar } from "@/features/chat/components/chat-sidebar";

export function ChatWorkspace() {
  return (
    <section aria-label="当前对话" className="h-full min-h-0 min-w-0">
      <Thread className="h-full" showComposer={false} />
    </section>
  );
}
