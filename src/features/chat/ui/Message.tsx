import { MessagePrimitive } from "@assistant-ui/react";

import { DataParts } from "../assistant-ui/DataParts";
import { MarkdownText } from "../assistant-ui/MarkdownText";
import { ToolFallback } from "../assistant-ui/ToolFallback";

export function Message() {
  return (
    <MessagePrimitive.Root>
      <MessagePrimitive.Parts
        components={{
          Text: MarkdownText,
          data: {
            by_name: {
              todos: DataParts,
              mcp_snapshot: DataParts,
              subagents: DataParts,
            },
            Fallback: DataParts,
          },
          tools: {
            Fallback: ToolFallback,
          },
        }}
      />
      <MessagePrimitive.Error />
    </MessagePrimitive.Root>
  );
}
