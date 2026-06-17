import { ThreadPrimitive } from "@assistant-ui/react";

import { Message } from "./Message";
import { Composer } from "./Composer";

export function Thread() {
  return (
    <ThreadPrimitive.Root className="opendesign-thread">
      <ThreadPrimitive.Viewport className="opendesign-thread__viewport">
        <ThreadPrimitive.Empty>
          <div className="opendesign-chat__empty">今天我能帮你什么？</div>
        </ThreadPrimitive.Empty>
        <div className="opendesign-message-list" aria-label="消息列表">
          <ThreadPrimitive.Messages>
            {({ message }) => (message.composer.isEditing ? <Composer threadId="thread-local" /> : <Message />)}
          </ThreadPrimitive.Messages>
        </div>
        <ThreadPrimitive.ScrollToBottom className="opendesign-scroll-bottom" aria-label="滚动到底部">
          ↓
        </ThreadPrimitive.ScrollToBottom>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
}
