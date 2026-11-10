"use client";
import type { ReactNode } from "react";
import type { ToolCallMessagePartProps } from "@assistant-ui/react";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { useToolUIScope } from "./tool-ui-context";
import { presentTool } from "./tool-presentation";

export function ToolCallFrame({
  part,
  children,
  resultLabel,
}: {
  part: ToolCallMessagePartProps;
  children: ReactNode;
  resultLabel?: string;
}) {
  const scope = useToolUIScope(part);
  const waiting =
    !scope.readOnly && scope.externallyOwnedApprovalIds?.has(part.toolCallId);
  const presentation = presentTool(
    waiting ? { ...part, status: { type: "requires-action" } } : part,
    scope,
  );
  const owned =
    scope.readOnly || scope.externallyOwnedApprovalIds?.has(part.toolCallId);
  return (
    <ToolFallback
      {...part}
      approvalOwned={!!owned}
      presentation={{
        icon: presentation.Icon,
        title: presentation.title,
        stateLabel: presentation.stateLabel ?? resultLabel,
        liveRunning: presentation.liveRunning,
      }}
    >
      {children}
    </ToolFallback>
  );
}
