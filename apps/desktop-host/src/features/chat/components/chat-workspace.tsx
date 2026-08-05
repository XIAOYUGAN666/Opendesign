import { Thread } from "@/components/assistant-ui/thread";
import {
  ChatComposer,
  ChatSubmissionProvider,
} from "@/features/chat/components/chat-composer";
import { ChatSidebar } from "@/features/chat/components/chat-sidebar";

export { ChatSidebar } from "@/features/chat/components/chat-sidebar";

export function ChatWorkspace() {
  return (
    <ChatSubmissionProvider>
      <div className="grid h-dvh min-w-0 grid-cols-[18rem_minmax(0,1fr)]">
        <ChatSidebar />
        <section aria-label="当前对话" className="min-w-0">
          <Thread className="h-full" composer={<ChatComposer />} />
        </section>
      </div>
    </ChatSubmissionProvider>
  );
}
