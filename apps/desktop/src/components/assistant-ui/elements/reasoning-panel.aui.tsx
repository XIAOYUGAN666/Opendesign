"use client";

import {
  MessagePrimitive,
  useAuiState,
  useMessageTiming,
} from "@assistant-ui/react";
import { useMemo, useState } from "react";

import {
  ReasoningPanel,
  type ReasoningPanelProps,
  type ReasoningStep,
} from "@/components/assistant-ui/elements/reasoning-panel";

export type StaticReasoningGroupProps = {
  group: MessagePrimitive.GroupedParts.GroupPart;
};

export function StaticReasoningGroup({
  group,
}: StaticReasoningGroupProps): React.ReactElement | null {
  const parts = useAuiState((s) => s.message.parts);
  const timing = useMessageTiming();
  const [userOpen, setUserOpen] = useState<boolean | null>(null);

  const steps = useMemo<ReasoningStep[]>(
    () =>
      group.indices.flatMap((index) => {
        const part = parts[index];
        if (part?.type !== "reasoning") return [];

        return [
          {
            title: part.unstable_summary ?? "Thinking",
            body: part.text,
          },
        ];
      }),
    [group.indices, parts],
  );

  if (steps.length === 0) return null;

  const streaming = group.status.type === "running";
  const restingLabel = timing?.totalStreamTime
    ? `Thought for ${Math.round(timing.totalStreamTime / 1000)}s`
    : "Done thinking";

  const panelProps: ReasoningPanelProps = {
    steps,
    visibleSteps: steps.length,
    streaming,
    open: userOpen ?? streaming,
    onOpenChange: setUserOpen,
    restingLabel,
  };

  return <ReasoningPanel {...panelProps} />;
}
