import { ComposerPrimitive, ThreadPrimitive } from "@assistant-ui/react";
import { ThreadModelSelector } from "./ThreadModelSelector";

export function ThreadView() {
  return (
    <ThreadPrimitive.Root>
      <header>
        <ThreadModelSelector />
      </header>
      <ThreadPrimitive.Viewport>
        <ThreadPrimitive.Messages>
          {({ message }) => (
            <article data-role={message.role}>
              <strong>{message.role}</strong>
            </article>
          )}
        </ThreadPrimitive.Messages>
      </ThreadPrimitive.Viewport>
      <ComposerPrimitive.Root>
        <ComposerPrimitive.Input aria-label="任务输入" />
        <ComposerPrimitive.Send>发送</ComposerPrimitive.Send>
      </ComposerPrimitive.Root>
    </ThreadPrimitive.Root>
  );
}
