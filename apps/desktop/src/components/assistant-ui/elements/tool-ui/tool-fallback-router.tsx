"use client";
import type { ToolCallMessagePartComponent } from "@assistant-ui/react";
import { MCPToolUI } from "./mcp-tool-ui";
import { ToolJSON, ToolStructuredResult } from "./tool-content";
import { useToolUIScope } from "./tool-ui-context";
import { ToolCallFrame } from "./tool-call-frame";

export const ToolFallbackRouter: ToolCallMessagePartComponent = (part) => {
  const scope = useToolUIScope(part);
  if (scope.descriptor) return <MCPToolUI {...part} />;
  const result =
    part.isError && part.artifact == null ? undefined : part.result;
  const hasResult = result !== undefined || part.artifact != null;
  return (
    <ToolCallFrame part={part}>
      {(part.argsText || hasResult) && (
        <section className="divide-y overflow-hidden rounded-xl border bg-muted/40">
          {part.argsText && (
            <div className="p-3">
              <h4 className="mb-2 text-xs text-muted-foreground">调用参数</h4>
              <ToolJSON value={part.argsText} />
            </div>
          )}
          {hasResult && (
            <div className="p-3">
              <h4 className="mb-2 text-xs text-muted-foreground">返回结果</h4>
              <ToolStructuredResult
                result={result}
                artifact={part.artifact}
                preserveText
              />
            </div>
          )}
        </section>
      )}
    </ToolCallFrame>
  );
};
