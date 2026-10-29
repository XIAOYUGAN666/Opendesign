import type { ReactNode } from "react";

import { ChatHeader } from "@/components/chat/chat-header";

export default function ConversationLayout({
  children,
}: {
  children: ReactNode;
}) {
  return (
    <section
      aria-label="对话区域"
      className="flex h-full min-h-0 min-w-0 flex-col overflow-hidden"
    >
      <ChatHeader />
      <div className="min-h-0 min-w-0 flex-1 overflow-hidden">{children}</div>
    </section>
  );
}
