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
  title,
  readOnlyDetails = false,
}: {
  part: ToolCallMessagePartProps;
  children: ReactNode;
  resultLabel?: string;
  title?: string;
  readOnlyDetails?: boolean;
}) {
  const scope = useToolUIScope(part);
  const waiting =
    !scope.readOnly && scope.externallyOwnedApprovalIds?.has(part.toolCallId);
  const status = waiting
    ? { type: "requires-action" as const, reason: "interrupt" as const }
    : part.status;
  const presentation = presentTool({ ...part, status }, scope);
  const owned =
    scope.readOnly || scope.externallyOwnedApprovalIds?.has(part.toolCallId);
  return (
    <ToolFallback
      {...part}
      status={status}
      approvalOwned={readOnlyDetails || !!owned}
      presentation={{
        icon: presentation.Icon,
        title: title ?? presentation.title,
        stateLabel: presentation.stateLabel || resultLabel,
        liveRunning: presentation.liveRunning,
      }}
    >
      {children}
    </ToolFallback>
  );
}
