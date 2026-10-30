"use client";
import type { ToolCallMessagePartComponent } from "@assistant-ui/react";
import { ToolCallFrame } from "./tool-call-frame";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
export const KnowledgeSearchToolUI: ToolCallMessagePartComponent = (part) => (
  <ToolCallFrame part={part}>
    <section className="overflow-hidden rounded-xl border bg-muted/40">
      <div className="px-4 py-3 text-xs">
        {String(part.args.query ?? part.argsText)}
      </div>
      <div className="max-h-[min(280px,35vh)] overflow-auto border-t p-4">
        {typeof part.result === "string" &&
        !part.isError &&
        part.artifact == null ? (
          <p className="whitespace-pre-wrap text-sm leading-relaxed">
            {part.result}
          </p>
        ) : (
          <ToolFallback.Result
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
