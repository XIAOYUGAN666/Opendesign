"use client";

import { useEffect, useRef, useState } from "react";
import { BookOpenIcon, WrenchIcon } from "lucide-react";
import {
  MessagePrimitive,
  useAuiState,
  type FileMessagePartComponent,
  type ImageMessagePartComponent,
  type PartState,
  type ThreadAssistantMessagePart,
} from "@assistant-ui/react";
import {
  useLangChainInterrupts,
  useLangChainState,
} from "@assistant-ui/react-langchain";

import { AssistantLoadingState } from "@/components/assistant-ui/elements/loading-state.aui";
import { File } from "@/components/assistant-ui/elements/file";
import { Image } from "@/components/assistant-ui/elements/image";
import { Reasoning } from "@/components/assistant-ui/elements/reasoning.aui";
import {
  AssistantMessageShell,
  DefaultAssistantMessage,
} from "@/components/assistant-ui/elements/thread.aui";
import {
  ToolTimeline,
  type TimelineStep,
} from "@/components/assistant-ui/elements/tool-timeline";
import { AssistantThinkingStatus } from "@/components/assistant-ui/elements/assistant-thinking-status";
import { ProjectToolCallPresentation } from "@/components/chat/tool-call-presentation";
import { KnowledgeCitationTextPart } from "@/components/chat/knowledge-citation-text-part";
import {
  KnowledgeAnswerGateContext,
  KnowledgeCitationContext,
} from "@/components/chat/knowledge-citation-text";
import { parseApprovalInterrupt } from "@/lib/agent-server/approval-contract";
import {
  parseKnowledgeCitations,
  parseKnowledgeTaskArgs,
  knowledgeAnswerGate,
} from "@/lib/agent-server/knowledge-research-contract";
import {
  formatTurnDuration,
  parseTurnActivity,
  parseTurnActivityBoundary,
  type TurnActivityStateV1,
} from "@/lib/agent-server/turn-activity-contract";

export type ActivitySegment = TimelineStep &
  Readonly<{ partIndices: readonly number[] }>;
export type ActivityPartition = Readonly<{
  markerIndex: number | null;
  activityPartIndices: readonly number[];
  finalPartIndices: readonly number[];
  segments: readonly ActivitySegment[];
  activity: TurnActivityStateV1;
}>;
export type ActivityPartitionResult =
  | Readonly<{ status: "timeline"; value: ActivityPartition }>
  | Readonly<{ status: "fallback" }>;

export const SETTLED_ACTIVITY_LABEL = "状态未确认";

export function getActivityPresentationStatus(
  activityStatus: TurnActivityStateV1["status"],
  messageRunning: boolean,
): "running" | "completed" | "settled" {
  if (activityStatus === "completed") return "completed";
  // A stopped stream without the server's completion boundary is uncertain.
  // Stop the presentation-only timer without claiming the run completed.
  return messageRunning ? "running" : "settled";
}

type ProjectToolPart = Extract<
  ThreadAssistantMessagePart,
  { type: "tool-call" }
> & {
  status?: Readonly<{ type?: string }>;
  isError?: boolean;
};

function toolVerb(part: ProjectToolPart) {
  if (part.status?.type === "running") return "正在调用";
  if (part.status?.type === "requires-action") return "等待审批";
  if (part.status?.type === "incomplete") return "调用未完成";
  return part.isError ? "调用失败" : "已调用";
}

function buildSegments(
  parts: readonly ThreadAssistantMessagePart[],
  indices: readonly number[],
): readonly ActivitySegment[] | undefined {
  const segments: ActivitySegment[] = [];
  let pending: number[] = [];
  const seen = new Set<string>();
  for (const index of indices) {
    pending.push(index);
    const part = parts[index];
    if (part?.type !== "tool-call") continue;
    if (!part.toolCallId || seen.has(part.toolCallId) || !part.toolName)
      return undefined;
    seen.add(part.toolCallId);
    const knowledgeTask =
      part.toolName === "task" && parseKnowledgeTaskArgs(part.args) !== null;
    segments.push({
      id: part.toolCallId,
      verb: toolVerb(part as ProjectToolPart),
      chip: knowledgeTask ? "知识库研究员" : part.toolName,
      icon: knowledgeTask ? BookOpenIcon : WrenchIcon,
      partIndices: pending,
    });
    pending = [];
  }
  if (segments.length === 0) return undefined;
  if (pending.length > 0) {
    const last = segments.at(-1)!;
    segments[segments.length - 1] = {
      ...last,
      partIndices: [...last.partIndices, ...pending],
    };
  }
  return segments;
}

export function partitionTurnActivityMessage(input: {
  messageId: string;
  parts: readonly ThreadAssistantMessagePart[];
  state: unknown;
}): ActivityPartitionResult {
  const state = parseTurnActivity(input.state);
  if (state.status !== "valid" || !state.value.hasToolActivity)
    return { status: "fallback" };
  const markers = input.parts
    .map((part, index) => ({ index, parsed: parseTurnActivityBoundary(part) }))
    .filter((entry) => entry.parsed.status === "valid");
  const current = state.value;
  const activity =
    current.assistantMessageId === input.messageId ||
    current.boundaryParentMessageId === input.messageId
      ? current
      : markers.length === 1 &&
          markers[0]!.parsed.status === "valid" &&
          (markers[0]!.parsed.value.assistantMessageId === input.messageId ||
            markers[0]!.parsed.value.boundaryParentMessageId ===
              input.messageId)
        ? markers[0]!.parsed.value
        : null;
  if (activity === null) return { status: "fallback" };
  let markerIndex: number | null = null;
  let activityIndices: number[];
  let finalIndices: number[];
  if (activity.status === "completed") {
    if (markers.length !== 1) return { status: "fallback" };
    const marker = markers[0]!;
    if (
      marker.parsed.status !== "valid" ||
      marker.parsed.value.activityId !== activity.activityId
    )
      return { status: "fallback" };
    markerIndex = marker.index;
    if (
      input.parts
        .slice(marker.index + 1)
        .some((part) => part.type === "tool-call")
    )
      return { status: "fallback" };
    activityIndices = Array.from({ length: marker.index }, (_, index) => index);
    let cursor = marker.index + 1;
    while (input.parts[cursor]?.type === "reasoning") {
      activityIndices.push(cursor++);
    }
    finalIndices = Array.from(
      { length: input.parts.length - cursor },
      (_, offset) => cursor + offset,
    );
    if (finalIndices.length === 0) return { status: "fallback" };
  } else {
    if (markers.length !== 0) return { status: "fallback" };
    activityIndices = input.parts.map((_, index) => index);
    finalIndices = [];
  }
  const segments = buildSegments(input.parts, activityIndices);
  if (!segments) return { status: "fallback" };
  const covered = [
    ...activityIndices,
    ...finalIndices,
    ...(markerIndex === null ? [] : [markerIndex]),
  ];
  if (
    new Set(covered).size !== input.parts.length ||
    covered.length !== input.parts.length
  )
    return { status: "fallback" };
  return {
    status: "timeline",
    value: {
      markerIndex,
      activityPartIndices: activityIndices,
      finalPartIndices: finalIndices,
      segments,
      activity,
    },
  };
}

const AssistantFile: FileMessagePartComponent = File;
const AssistantImage: ImageMessagePartComponent = Image;
const PROJECT_MESSAGE_PART_COMPONENTS = {
  Text: KnowledgeCitationTextPart,
  Reasoning,
  File: AssistantFile,
  Image: AssistantImage,
  tools: { Fallback: ProjectToolCallPresentation },
};

function useTurnActivityOpen(active: boolean) {
  const [open, setOpen] = useState(active);
  const toggled = useRef(false);
  const previousActive = useRef(active);
  useEffect(() => {
    if (previousActive.current && !active && !toggled.current) setOpen(false);
    previousActive.current = active;
  }, [active]);
  return [
    open,
    (value: boolean) => {
      toggled.current = true;
      setOpen(value);
    },
  ] as const;
}

function useActiveElapsed(startedAt: string, active: boolean) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [active]);
  const start = Date.parse(startedAt);
  const elapsed = now - start;
  return Number.isSafeInteger(elapsed) && elapsed >= 0
    ? formatTurnDuration(elapsed)
    : undefined;
}

export function ProjectAssistantMessage() {
  const messageId = useAuiState((state) => state.message.id);
  const messageParts = useAuiState((state) => state.message.parts);
  const messageRunning = useAuiState(
    (state) => state.message.status?.type === "running",
  );
  const state = useLangChainState<unknown>("turn_activity");
  const interrupts = useLangChainInterrupts();
  const partition = partitionTurnActivityMessage({
    messageId,
    parts: messageParts as unknown as readonly ThreadAssistantMessagePart[],
    state,
  });
  const citationParts = messageParts.filter(
    (part) => part.type === "data" && part.name === "knowledge_citations",
  );
  const parsed =
    citationParts.length === 1 && citationParts[0]?.type === "data"
      ? parseKnowledgeCitations(citationParts[0].data)
      : null;
  const hasTask = messageParts.some(
    (part) =>
      part.type === "tool-call" &&
      part.toolCallId === parsed?.taskToolCallId &&
      part.toolName === "task" &&
      parseKnowledgeTaskArgs(part.args) !== null,
  );
  const citations = hasTask ? parsed : null;
  const knowledgeTasks = messageParts.filter(
    (part): part is Extract<PartState, { type: "tool-call" }> =>
      part.type === "tool-call" &&
      part.toolName === "task" &&
      parseKnowledgeTaskArgs(part.args) !== null,
  );
  const answerGate =
    knowledgeTasks.length === 0
      ? null
      : knowledgeTasks.length !== 1
        ? "failed"
        : knowledgeAnswerGate(
            knowledgeTasks[0].toolCallId,
            knowledgeTasks[0].result,
            citations,
          );
  if (partition.status !== "timeline")
    return (
      <KnowledgeAnswerGateContext.Provider value={answerGate}>
        <KnowledgeCitationContext.Provider value={citations}>
          <DefaultAssistantMessage Text={KnowledgeCitationTextPart} />
        </KnowledgeCitationContext.Provider>
      </KnowledgeAnswerGateContext.Provider>
    );
  return (
    <KnowledgeAnswerGateContext.Provider value={answerGate}>
      <KnowledgeCitationContext.Provider value={citations}>
        <TimelineAssistantMessage
          partition={partition.value}
          messageParts={messageParts}
          messageRunning={messageRunning}
          interrupts={interrupts}
        />
      </KnowledgeCitationContext.Provider>
    </KnowledgeAnswerGateContext.Provider>
  );
}

function TimelineAssistantMessage({
  partition,
  messageParts,
  messageRunning,
  interrupts,
}: {
  partition: ActivityPartition;
  messageParts: readonly PartState[];
  messageRunning: boolean;
  interrupts: ReturnType<typeof useLangChainInterrupts>;
}) {
  const { activity, segments, finalPartIndices } = partition;
  const toolIds = new Set(
    messageParts
      .filter((part) => part.type === "tool-call")
      .map((part) => part.toolCallId),
  );
  const hasMatchingApproval = interrupts.some((raw) => {
    const parsed = parseApprovalInterrupt(raw);
    return (
      parsed.status === "valid" &&
      parsed.interrupt.payload.actions.some((action) =>
        toolIds.has(action.tool_call_id),
      )
    );
  });
  const presentationStatus = getActivityPresentationStatus(
    activity.status,
    messageRunning,
  );
  const active = presentationStatus === "running";
  const [open, onOpenChange] = useTurnActivityOpen(active);
  const activeDuration = useActiveElapsed(
    activity.startedAt,
    active && !hasMatchingApproval,
  );
  const completedDuration =
    activity.elapsedMs === undefined
      ? undefined
      : formatTurnDuration(activity.elapsedMs);
  const label = hasMatchingApproval
    ? "等待审批"
    : active
      ? `正在处理${activeDuration ? ` · ${activeDuration.compact}` : ""}`
      : presentationStatus === "settled"
        ? SETTLED_ACTIVITY_LABEL
        : `用时${completedDuration ? ` ${completedDuration.compact}` : ""}`;
  return (
    <AssistantMessageShell
      afterContent={<AssistantThinkingStatus paused={hasMatchingApproval} />}
    >
      <ToolTimeline
        steps={segments}
        visibleSteps={segments.length}
        streaming={active && !hasMatchingApproval}
        open={open}
        onOpenChange={onOpenChange}
        restingLabel={label}
        activeLabel={label}
        stats={[]}
        className="max-w-none"
        renderStep={({ step }) => {
          const segment = step as ActivitySegment;
          return (
            <div className="flex flex-col gap-2">
              {segment.partIndices.map((index) => (
                <MessagePrimitive.PartByIndex
                  key={index}
                  index={index}
                  components={PROJECT_MESSAGE_PART_COMPONENTS}
                />
              ))}
            </div>
          );
        }}
      />
      {finalPartIndices.map((index) => (
        <MessagePrimitive.PartByIndex
          key={index}
          index={index}
          components={PROJECT_MESSAGE_PART_COMPONENTS}
        />
      ))}
      {messageRunning && !messageParts.some((part) => part.type === "text") ? (
        <AssistantLoadingState announce={false} />
      ) : null}
    </AssistantMessageShell>
  );
}
