"use client";

import { useAuiState } from "@assistant-ui/react";

import { ThinkingIndicator } from "@/components/assistant-ui/elements/thinking-indicator";

type ThinkingPart = Readonly<{
  type: string;
  toolName?: string;
  status?: Readonly<{ type?: string }>;
}>;

export type ThinkingInput = Readonly<{
  messageIsLast: boolean;
  messageRunning: boolean;
  threadRunning: boolean;
  paused: boolean;
  parts: readonly ThinkingPart[];
}>;

export function deriveThinkingLabel(input: ThinkingInput): string | undefined {
  if (
    !input.messageIsLast ||
    !input.messageRunning ||
    !input.threadRunning ||
    input.paused
  )
    return undefined;
  const runningTools = input.parts.filter(
    (part) => part.type === "tool-call" && part.status?.type === "running",
  );
  if (runningTools.length === 1)
    return `正在运行工具 · ${runningTools[0]!.toolName ?? "未知工具"}`;
  if (runningTools.length > 1) return `正在运行 ${runningTools.length} 个工具`;
  if (input.parts.length === 0) return "正在思考";
  const last = input.parts.at(-1);
  if (last?.type === "text" || last?.type === "reasoning") return undefined;
  return "正在继续处理";
}

export function useAssistantThinkingLabel(paused: boolean) {
  const messageIsLast = useAuiState((state) => state.message.isLast);
  const messageRunning = useAuiState(
    (state) => state.message.status?.type === "running",
  );
  const threadRunning = useAuiState((state) => state.thread.isRunning);
  const parts = useAuiState(
    (state) => state.message.parts as readonly ThinkingPart[],
  );
  return deriveThinkingLabel({
    messageIsLast,
    messageRunning,
    threadRunning,
    parts,
    paused,
  });
}

export function AssistantThinkingStatus({ paused }: { paused: boolean }) {
  const label = useAssistantThinkingLabel(paused);
  if (!label) return null;
  return (
    <ThinkingIndicator
      data-slot="aui_assistant-thinking-status"
      label={label}
      title={label}
      elapsed={undefined}
      role="status"
      aria-live="polite"
      aria-label={label}
      className="mx-2 min-w-0 overflow-hidden py-1 [&>span:nth-child(2)]:truncate"
    />
  );
}
