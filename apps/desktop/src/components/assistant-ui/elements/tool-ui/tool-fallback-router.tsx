"use client";
import type { ToolCallMessagePartComponent } from "@assistant-ui/react";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { MCPToolUI } from "./mcp-tool-ui";
import { useToolUIScope } from "./tool-ui-context";
import { ToolCallFrame } from "./tool-call-frame";

export const ToolFallbackRouter: ToolCallMessagePartComponent = (part) => {
  const scope = useToolUIScope(part);
  if (scope.descriptor) return <MCPToolUI {...part} />;
  return (
    <ToolCallFrame part={part}>
      <ToolFallback.Args argsText={part.argsText} />
      <ToolFallback.Result
        result={part.isError && part.artifact == null ? undefined : part.result}
        artifact={part.artifact}
      />
    </ToolCallFrame>
  );
};
