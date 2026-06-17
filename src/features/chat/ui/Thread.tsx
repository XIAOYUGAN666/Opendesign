import { ThreadPrimitive } from "@assistant-ui/react";

import { Message } from "./Message";

export function Thread() {
  return (
    <ThreadPrimitive.Root>
      <ThreadPrimitive.Viewport>
        <ThreadPrimitive.Empty>
          <div className="opendesign-chat__empty">今天我能帮你什么？</div>
        </ThreadPrimitive.Empty>
        <ThreadPrimitive.Messages components={{ Message }} />
        <ThreadPrimitive.ScrollToBottom />
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
}
