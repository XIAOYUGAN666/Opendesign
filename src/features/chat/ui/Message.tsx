import { MessagePrimitive } from "@assistant-ui/react";

export function Message() {
  return (
    <MessagePrimitive.Root>
      <MessagePrimitive.Parts />
      <MessagePrimitive.Error />
    </MessagePrimitive.Root>
  );
}
