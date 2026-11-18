"use client";
import type { ToolCallMessagePartComponent } from "@assistant-ui/react";
import { TerminalBlock } from "@/components/assistant-ui/elements/terminal-block";
import { ToolCallFrame } from "./tool-call-frame";
import { selectToolArtifact } from "@/lib/agent-server/tool-artifact-contract";
import { readToolMediaArtifact } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { ToolStructuredResult } from "./tool-content";
import { useToolUIScope } from "./tool-ui-context";

export const RunCommandToolUI: ToolCallMessagePartComponent = (part) => {
  const scope = useToolUIScope(part);
  const waiting =
    part.status.type === "requires-action" ||
    (!scope.readOnly && scope.externallyOwnedApprovalIds?.has(part.toolCallId));
  const reviewPreview = waiting
    ? scope.approvalPreviews?.get(part.toolCallId)
    : undefined;
  const command =
    typeof part.args.command === "string" ? part.args.command : part.argsText;
  const artifact = selectToolArtifact(
    part.artifact,
    undefined,
  ).originalArtifact;
  const exit =
    artifact &&
    typeof artifact === "object" &&
    "exit_code" in artifact &&
    typeof artifact.exit_code === "number"
      ? artifact.exit_code
      : null;
  const richResult =
    !!readToolMediaArtifact(part.artifact) ||
    (part.result !== undefined && typeof part.result !== "string");
  const output = richResult
    ? ""
    : typeof part.result === "string"
      ? part.result
      : part.result === undefined
        ? ""
        : JSON.stringify(part.result, null, 2);
  const lines = output ? output.split("\n") : [];
  return (
    <ToolCallFrame part={part} title={reviewPreview}>
      {waiting ? (
        <section
          aria-label="等待授权执行的工具卡"
          className="min-h-20 rounded-xl border bg-muted/40 px-4 py-3"
        >
          {reviewPreview ? (
            <pre className="text-code whitespace-pre-wrap wrap-anywhere">
              {reviewPreview}
            </pre>
          ) : (
            <p className="text-body-small text-muted-foreground">
              等待批准后执行
            </p>
          )}
        </section>
      ) : (
        <TerminalBlock
          className="max-w-none rounded-xl bg-muted/40"
          command={command}
          lines={lines}
          visibleCount={lines.length}
          done={part.status.type !== "running"}
          exitCode={exit}
          maxCollapsedLines={12}
        />
      )}
      {!waiting && richResult && (
        <ToolStructuredResult result={part.result} artifact={part.artifact} />
      )}
      {!output && !richResult && !waiting && (
        <p className="text-xs text-muted-foreground">
          {part.status.type === "running" ? "等待返回结果" : "无返回内容"}
        </p>
      )}
    </ToolCallFrame>
  );
};
