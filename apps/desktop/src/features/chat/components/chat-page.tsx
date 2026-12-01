"use client";

import { MyAssistant } from "@/features/chat/MyAssistant";
import { ThreadLoadView } from "@/features/chat/components/thread-load-view";
import { useChatAvailability } from "@/features/chat/use-chat-availability";

export function ChatPage() {
  const availability = useChatAvailability();
  if (availability.phase === "ready") {
    return (
      <div className="h-full min-h-0 min-w-0">
        <MyAssistant />
      </div>
    );
  }

  if (availability.phase === "unavailable") {
    return (
      <ThreadLoadView
        failed
        connectionUnavailable
        onRetry={availability.retry}
      />
    );
  }
  return <ThreadLoadView />;
}
