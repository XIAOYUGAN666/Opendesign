"use client";
import type { ToolCallMessagePartComponent } from "@assistant-ui/react";
import { selectToolArtifact } from "@/lib/agent-server/tool-artifact-contract";
import { CodeDiff } from "@/components/assistant-ui/elements/code-diff";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { ToolCallFrame } from "./tool-call-frame";
import { useToolUIScope } from "./tool-ui-context";
import { buildFileChangeView } from "./file-change-view";
export const EditFileToolUI: ToolCallMessagePartComponent = (part) => {
  const scope = useToolUIScope(part);
  const source = scope.source;
  const selected = selectToolArtifact(
    part.artifact,
    source
      ? {
          threadId: source.threadId,
          logicalRunId: source.logicalRunId,
          branchCheckpointId: source.branchCheckpointId ?? null,
          taskToolCallId: source.taskToolCallId ?? null,
          sourceMessageId: source.sourceMessageId,
          toolCallId: part.toolCallId,
        }
      : undefined,
  );
  const record = selected.fileChange;
  const view =
    record && part.status.type === "complete" && !part.isError
      ? buildFileChangeView(record)
      : undefined;
  return (
    <ToolCallFrame part={part}>
      <div className="space-y-2">
        {view?.kind === "diff" ? (
          <CodeDiff
            filename={view.filename}
            lines={view.lines}
            additions={view.additions}
            deletions={view.deletions}
            cycle={0}
            animate={false}
            className="max-w-none rounded-xl bg-muted/40 [&_[data-slot]]:max-h-[min(280px,35vh)]"
          />
        ) : view?.kind === "unchanged" ? (
          <p className="text-xs text-muted-foreground">无内容变化</p>
        ) : (
          <p className="text-xs text-muted-foreground">
            {part.status.type === "running"
              ? "等待返回结果"
              : part.status.type === "requires-action"
                ? "待执行的替换内容"
                : `此调用的差异不可用${view?.kind === "unavailable" ? `：${view.reason}` : ""}`}
          </p>
        )}
        {view?.kind === "diff" && view.newlineNote && (
          <p className="text-xs text-muted-foreground">{view.newlineNote}</p>
        )}
        <div className="flex gap-3 text-xs text-muted-foreground">
          <span>replace_all: {String(part.args.replace_all ?? false)}</span>
        </div>
        <details>
          <summary className="cursor-pointer text-xs text-muted-foreground">
            编辑参数
          </summary>
          <ToolFallback.Args argsText={part.argsText} />
        </details>
        <ToolFallback.Result
          result={
            part.isError && part.artifact == null ? undefined : part.result
          }
          artifact={selected.originalArtifact}
        />
      </div>
    </ToolCallFrame>
  );
};
