"use client";

import { useState } from "react";
import { AlertCircleIcon, ChevronDownIcon } from "lucide-react";
import type {
  ToolCallMessagePartComponent,
  ToolCallMessagePartStatus,
} from "@assistant-ui/react";
import { useAuiState } from "@assistant-ui/react";
import {
  useLangChainInterrupts,
  useLangChainStream,
  useLangChainSubagents,
} from "@assistant-ui/react-langchain";
import { useMessages, useToolCalls } from "@langchain/react";

import { ToolCall } from "@/components/assistant-ui/elements/tool-call";
import {
  ToolFallbackArgs,
  ToolFallbackContent,
  ToolFallbackResult,
  ToolFallbackRoot,
} from "@/components/assistant-ui/elements/tool-fallback.aui";
import { CollapsibleTrigger } from "@/components/ui/collapsible";
import { KnowledgeSubagentPresentation } from "@/components/chat/knowledge-subagent-presentation";
import {
  parseKnowledgeTaskArgs,
  parseKnowledgeTaskOutcome,
} from "@/lib/agent-server/knowledge-research-contract";
import { findKnowledgeSubagent } from "@/lib/agent-server/knowledge-subagent-discovery";
import { parseApprovalInterrupt } from "@/lib/agent-server/approval-contract";

type ToolPhase = ToolCallMessagePartStatus["type"];

export function toDisplayText(value: unknown, phase: ToolPhase): string {
  if (value === undefined)
    return phase === "running" ? "工具仍在运行" : "工具未返回可展示结果";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2) ?? "工具结果无法展示";
  } catch {
    return "工具结果无法展示";
  }
}

function exceptionalLabel(
  status: ToolCallMessagePartStatus,
  isError?: boolean,
) {
  if (isError) return "工具调用失败";
  if (status.type === "requires-action") return "工具等待审批";
  if (status.type === "incomplete" && status.reason === "cancelled")
    return "工具调用已取消";
  if (status.type === "incomplete") return "工具调用未完成";
  return "工具状态不可用";
}

function WorkspaceToolStateDisclosure({
  toolName,
  argsText,
  result,
  status,
  isError,
}: {
  toolName: string;
  argsText: string;
  result: unknown;
  status: ToolCallMessagePartStatus;
  isError?: boolean;
}) {
  const pending = status.type === "requires-action";
  const [open, setOpen] = useState(pending);
  const label = exceptionalLabel(status, isError);
  return (
    <ToolFallbackRoot open={open} onOpenChange={setOpen}>
      <CollapsibleTrigger className="text-muted-foreground hover:text-foreground flex min-w-0 items-center gap-2 py-1.5 text-sm transition-colors outline-none">
        <AlertCircleIcon className="size-4 shrink-0" aria-hidden />
        <span className="min-w-0 break-words text-start">
          {label}: <b>{toolName}</b>
        </span>
        <ChevronDownIcon className="size-4 shrink-0 -rotate-90 transition-transform group-data-open/trigger:rotate-0 motion-reduce:transition-none" />
      </CollapsibleTrigger>
      <ToolFallbackContent>
        {pending && <p>正在等待审批，请在审批卡中作出决定。</p>}
        <ToolFallbackArgs argsText={argsText} />
        <ToolFallbackResult result={toDisplayText(result, status.type)} />
      </ToolFallbackContent>
    </ToolFallbackRoot>
  );
}

function KnowledgeTaskPart({
  toolCallId,
  status,
  stopped,
  result,
}: {
  toolCallId: string;
  status: ToolCallMessagePartStatus;
  stopped: boolean;
  result: unknown;
}) {
  const discovered = useLangChainSubagents();
  const stream = useLangChainStream();
  const outcome = parseKnowledgeTaskOutcome(result);
  if (
    stopped ||
    (status.type === "incomplete" && status.reason === "cancelled")
  ) {
    return (
      <KnowledgeSubagentPresentation
        status="stopped"
        phase="已停止"
        childSteps={[]}
      />
    );
  }
  const snapshot = findKnowledgeSubagent(discovered, toolCallId);
  if (!snapshot || !stream) {
    const failed = outcome?.status === "failed";
    return (
      <KnowledgeSubagentPresentation
        status={
          failed ? "error" : status.type === "complete" ? "complete" : "running"
        }
        phase={
          failed
            ? "检索失败"
            : status.type === "complete"
              ? "已完成"
              : "正在启动"
        }
        childSteps={[]}
      />
    );
  }
  return (
    <ScopedKnowledgeTaskPart
      stream={stream}
      snapshot={snapshot}
      result={result}
    />
  );
}

function ScopedKnowledgeTaskPart({
  stream,
  snapshot,
  result,
}: {
  stream: NonNullable<ReturnType<typeof useLangChainStream>>;
  snapshot: NonNullable<ReturnType<typeof findKnowledgeSubagent>>;
  result: unknown;
}) {
  const messages = useMessages(stream, snapshot);
  const calls = useToolCalls(stream, snapshot);
  const outcome = parseKnowledgeTaskOutcome(result);
  const knowledgeCalls = calls.filter(
    (call) => call.name === "search_knowledge",
  );
  const phase =
    snapshot.status === "error" || outcome?.status === "failed"
      ? "检索失败"
      : snapshot.status === "complete"
        ? "已完成"
        : knowledgeCalls.some((call) => call.status === "running")
          ? "正在检索知识库"
          : messages.length > 1
            ? "正在整理证据"
            : "正在启动";
  const elapsed =
    snapshot.completedAt !== null &&
    snapshot.completedAt.getTime() >= snapshot.startedAt.getTime()
      ? `${Math.round((snapshot.completedAt.getTime() - snapshot.startedAt.getTime()) / 1000)} 秒`
      : undefined;
  return (
    <KnowledgeSubagentPresentation
      status={outcome?.status === "failed" ? "error" : snapshot.status}
      phase={phase}
      elapsed={elapsed}
      childSteps={knowledgeCalls.map((call) =>
        call.status === "running"
          ? "search_knowledge 正在检索"
          : call.status === "error"
            ? "search_knowledge 检索失败"
            : "search_knowledge 已返回证据",
      )}
    />
  );
}

export const WorkspaceToolCallPresentation: ToolCallMessagePartComponent = ({
  toolCallId,
  toolName,
  args,
  argsText,
  result,
  status,
  isError,
  timing,
}) => {
  const interrupts = useLangChainInterrupts();
  const isRunning = useAuiState((state) => state.thread.isRunning);
  const knowledgeTask =
    toolName === "task" && parseKnowledgeTaskArgs(args) !== null;
  const matchingApproval = interrupts.some((raw) => {
    const parsed = parseApprovalInterrupt(raw);
    return (
      parsed.status === "valid" &&
      parsed.interrupt.payload.actions.some(
        (action) => action.tool_call_id === toolCallId,
      )
    );
  });
  void timing;
  const normal =
    !isError && (status.type === "running" || status.type === "complete");
  const cancelledKnowledgeTask =
    !isError && status.type === "incomplete" && status.reason === "cancelled";
  const unmatchedPendingKnowledgeTask =
    !isError &&
    knowledgeTask &&
    status.type === "requires-action" &&
    !matchingApproval;
  const [open, setOpen] = useState(status.type === "running");
  if (
    knowledgeTask &&
    (normal || cancelledKnowledgeTask || unmatchedPendingKnowledgeTask)
  )
    return (
      <KnowledgeTaskPart
        toolCallId={toolCallId}
        status={status}
        stopped={unmatchedPendingKnowledgeTask && !isRunning}
        result={result}
      />
    );
  if (normal) {
    return (
      <ToolCall
        label="已调用工具"
        activeLabel="正在调用工具"
        query={toolName}
        request={argsText}
        result={toDisplayText(result, status.type)}
        running={status.type === "running"}
        open={open}
        onOpenChange={setOpen}
        className="max-w-none"
      />
    );
  }
  return (
    <WorkspaceToolStateDisclosure
      toolName={toolName}
      argsText={argsText}
      result={result}
      status={status}
      isError={isError}
    />
  );
};
