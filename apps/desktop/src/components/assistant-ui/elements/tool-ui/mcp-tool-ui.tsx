"use client";
import type { ToolCallMessagePartComponent } from "@assistant-ui/react";
import { ToolJSON, ToolStructuredResult } from "./tool-content";
import { ToolCallFrame } from "./tool-call-frame";
import { useToolUIScope } from "./tool-ui-context";

export const MCPToolUI: ToolCallMessagePartComponent = (part) => {
  const { descriptor } = useToolUIScope(part);
  return (
    <ToolCallFrame part={part}>
      <section className="overflow-hidden rounded-xl border bg-muted/40">
        {descriptor && (
          <header className="flex flex-wrap gap-3 border-b px-3 py-2 text-xs text-muted-foreground">
            <span>{descriptor.packageId}</span>
            <code className="break-all">{descriptor.nativeToolName}</code>
          </header>
        )}
        <div className="p-3">
          <h4 className="mb-2 text-xs text-muted-foreground">调用参数</h4>
          <ToolJSON value={part.argsText} />
        </div>
        <div className="border-t p-3">
          <h4 className="mb-2 text-xs text-muted-foreground">返回结果</h4>
          {part.result === undefined ? (
            <p className="text-xs text-muted-foreground">
              {part.status.type === "running" ? "等待返回结果" : "无返回内容"}
            </p>
          ) : (
            <ToolStructuredResult
              result={
                part.isError && part.artifact == null ? undefined : part.result
              }
              artifact={part.artifact}
            />
          )}
        </div>
      </section>
    </ToolCallFrame>
  );
};
