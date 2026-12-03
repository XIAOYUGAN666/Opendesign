"use client";

import {
  readUserInputHistory,
  readUserInputPrompt,
  UserInputAnswerBubble,
} from "@/components/assistant-ui/elements/tool-ui/user-input-tool-ui";
import {
  ActivityToolGroup,
  RepeatedToolCalls,
  ToolActivityGroup,
  ToolGroupDisclosureProvider,
} from "@/components/assistant-ui/elements/tool-ui/tool-group-presentation";
import { useThreadReadOnly } from "@/components/assistant-ui/elements/thread-readonly";
import {
  partitionRepeatedToolCalls,
  type PresentationPart,
} from "@/components/assistant-ui/elements/tool-ui/tool-presentation";
import { parseApprovalInterrupt } from "@/features/chat/approval-contract";
import { ToolUIContextProvider } from "@/components/assistant-ui/elements/tool-ui/tool-ui-context";
import { ToolFallbackRouter } from "@/components/assistant-ui/elements/tool-ui/tool-fallback-router";
import { ContextCompaction } from "@/components/assistant-ui/elements/tool-ui/context-compaction";
import { ComposerContextUsage } from "@/components/assistant-ui/elements/context-usage";
import { parseContextCompaction } from "@/features/chat/context-usage-contract";

import {
  createContext,
  memo,
  useCallback,
  useContext,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";
import {
  MessagePrimitive,
  ThreadPrimitive,
  useAuiState,
  groupPartByType,
  getExternalStoreMessages,
  type MessageTiming,
  type ThreadMessage,
  type ToolCallMessagePartComponent,
} from "@assistant-ui/react";
import { MessagePartComponent } from "@assistant-ui/core/react";
import {
  useLangChainState,
  useLangChainStream,
  useLangChainInterrupts,
  useLangChainError,
} from "@assistant-ui/react-langchain";
import {
  RunActivity,
  type RunActivityStatus,
} from "@/components/assistant-ui/elements/run-activity";

import {
  AssistantMessageShell,
  UserMessage,
  Thread,
  type ThreadProps,
} from "@/components/assistant-ui/elements/thread.aui";
import { MarkdownText } from "@/components/assistant-ui/elements/markdown-text";
import { File } from "@/components/assistant-ui/elements/file";
import { Image } from "@/components/assistant-ui/elements/image";
import {
  ReasoningRoot,
  ReasoningTrigger,
  ReasoningContent,
  ReasoningText,
} from "@/components/assistant-ui/elements/reasoning.aui";
import {
  formatRunElapsed,
  useTaskElapsed,
} from "@/components/assistant-ui/utils/task";
import {
  delegatedTaskTiming,
  DelegatedReportNotice,
  isDelegationPart,
  TaskGroupContent,
  useTaskIndex,
  type DelegatedActivity,
  type DelegatedReport,
  type PartComponents,
} from "./task-presentation";
import {
  getSourceMessageIds,
  parseRunActivityRecord,
} from "@/features/chat/run-activity-contract";
import type {
  RunSummaryRecord,
  SourceActivityRecord,
} from "@/features/chat/generated/presentation-contract";

export type RunActivityDisclosure = {
  isOpen(identity: string, fallback?: boolean): boolean;
  setOpen(identity: string, open: boolean): void;
};
export function useRunActivityDisclosure(preferences?: {
  initial: ReadonlyMap<string, boolean>;
  onChange: (choices: ReadonlyMap<string, boolean>) => void;
}): RunActivityDisclosure {
  const [choices, setChoices] = useState<ReadonlyMap<string, boolean>>(
    preferences?.initial ?? new Map(),
  );
  const setOpen = useCallback(
    (identity: string, open: boolean) =>
      setChoices((previous) => {
        const next = new Map(previous).set(identity, open);
        preferences?.onChange(next);
        return next;
      }),
    [preferences],
  );
  return useMemo(
    () => ({
      isOpen: (identity: string, fallback = false) =>
        choices.get(identity) ?? fallback,
      setOpen,
    }),
    [choices, setOpen],
  );
}
const EMPTY_UI: readonly unknown[] = [];
const EMPTY_OWNERS: ReadonlySet<string> = new Set();
function originalIds(message: ThreadMessage) {
  const ids = getSourceMessageIds(message);
  return ids.length ? ids : [message.id];
}
function partSource(
  part: ThreadMessage["content"][number],
  message: ThreadMessage,
  sources: ReadonlyMap<string, SourceActivityRecord>,
) {
  const ids = getSourceMessageIds(part);
  const fallback = originalIds(message);
  const ownerIds = ids.length ? ids : fallback.length === 1 ? fallback : [];
  const records = ownerIds.map((id) => sources.get(id));
  const first = records[0];
  return first &&
    records.every(
      (item) =>
        item?.logicalRunId === first.logicalRunId &&
        item?.classification === first.classification,
    )
    ? first
    : undefined;
}
function isPreviewText(
  part: ThreadMessage["content"][number],
  message: ThreadMessage,
  previews: ReadonlySet<string>,
) {
  if (part.type !== "text") return false;
  const ids = getSourceMessageIds(part);
  const ownerIds = ids.length ? ids : originalIds(message);
  return ownerIds.length === 1 && previews.has(ownerIds[0]!);
}
export type ActivityScopeInput = {
  threadId: string;
  taskToolCallId: string | null;
  ui: readonly unknown[];
  isRunning: boolean;
  isLoading: boolean;
  pending: boolean;
  error: unknown;
  interrupts?: { id: string; value: unknown }[];
  delegatedTask?: DelegatedActivity;
  delegatedReports?: readonly DelegatedReport[];
};
function commandApprovalPreviews(
  interrupts: ReturnType<typeof useLangChainInterrupts>,
): ReadonlyMap<string, string> {
  const previews = new Map<string, string>();
  const seen = new Set<string>();
  for (const interrupt of interrupts) {
    const parsed = parseApprovalInterrupt(interrupt);
    if (parsed.status !== "valid") return new Map<string, string>();
    for (const action of parsed.interrupt.payload.actions) {
      if (seen.has(action.tool_call_id)) return new Map<string, string>();
      seen.add(action.tool_call_id);
      if (action.display.detail)
        previews.set(action.tool_call_id, action.display.detail);
    }
  }
  return previews;
}
function useDerivedRunFacts(input?: ActivityScopeInput) {
  const rootUi = useLangChainState<readonly unknown[]>("ui", EMPTY_UI);
  const ui = input?.ui ?? rootUi;
  const stream = useLangChainStream();
  const threadId = input?.threadId ?? stream?.threadId;
  const compactions = useMemo(() => {
    if (input || !threadId) return [];
    return ui.flatMap((item) => {
      const entry = item as { name?: unknown; props?: unknown } | null;
      if (entry?.name !== "context_compaction") return [];
      const record = parseContextCompaction(entry.props);
      return record?.threadId === threadId ? [record] : [];
    });
  }, [input, threadId, ui]);
  const messages = useAuiState((state) => state.thread.messages);
  const delegatedReports = input?.delegatedReports;
  const reportsByMessage = useMemo(() => {
    const byMessage = new Map<string, DelegatedReport[]>();
    if (!delegatedReports?.length) return byMessage;
    const assistantMessages = messages.filter(
      (message) => message.role === "assistant",
    );
    for (const report of delegatedReports) {
      const message = report.messageId
        ? assistantMessages.find((candidate) =>
            originalIds(candidate).includes(report.messageId!),
          )
        : assistantMessages.at(-1);
      if (message)
        byMessage.set(message.id, [
          ...(byMessage.get(message.id) ?? []),
          report,
        ]);
    }
    return byMessage;
  }, [delegatedReports, messages]);
  const runtimeRunning = useAuiState((state) => state.thread.isRunning);
  const runtimeLoading = useAuiState((state) => state.thread.isLoading);
  const isRunning = input
    ? input.isRunning
    : runtimeRunning || !!stream?.isLoading;
  const isLoading = input
    ? input.isLoading
    : runtimeLoading || !!stream?.isLoading;
  const interrupts = useLangChainInterrupts();
  const rootPending = interrupts.length > 0;
  const waitingQuestion =
    !input && interrupts.length === 1 && interrupts[0]?.id
      ? readUserInputPrompt(interrupts[0].value)
      : undefined;
  const pendingQuestion =
    waitingQuestion?.mode === "blocking" &&
    waitingQuestion.threadId === threadId;
  const approvalPreviews = useMemo(
    () =>
      commandApprovalPreviews(input ? (input.interrupts ?? []) : interrupts),
    [input, interrupts],
  );
  const rootError = useLangChainError();
  const paused = input?.delegatedTask?.status === "paused";
  const pending = input ? input.pending : rootPending;
  const delegatedTask = input?.delegatedTask;
  const error = input
    ? input.error
    : paused || isRunning
      ? undefined
      : rootError;
  const records = useMemo(() => {
    const runs = new Map<string, RunSummaryRecord>();
    const sources = new Map<string, SourceActivityRecord>();
    for (const item of ui) {
      if (!item || typeof item !== "object") continue;
      const raw = item as { name?: unknown; props?: unknown };
      if (raw.name !== "run_activity") continue;
      const record = parseRunActivityRecord(raw.props);
      if (
        !record ||
        (threadId && record.threadId !== threadId) ||
        (record.taskToolCallId ?? null) !== (input?.taskToolCallId ?? null)
      )
        continue;
      if (record.recordKind === "run") {
        const prior = runs.get(record.logicalRunId);
        // Native child state can replay its parent's older UI snapshot. A
        // confirmed terminal fact must not regress to that admission record.
        if (!prior?.terminal || record.terminal)
          runs.set(record.logicalRunId, record);
      } else if (record.recordKind === "source")
        sources.set(record.sourceMessageId, record);
    }
    for (const [id, source] of sources) {
      const run = runs.get(source.logicalRunId);
      if (
        !run ||
        run.threadId !== source.threadId ||
        (run.branchCheckpointId ?? null) !== (source.branchCheckpointId ?? null)
      )
        sources.delete(id);
    }
    const selectedRunsByUser = new Map<string, RunSummaryRecord>();
    for (const run of runs.values()) {
      if (run.userMessageId) selectedRunsByUser.set(run.userMessageId, run);
    }
    return { runs, sources, selectedRunsByUser };
  }, [ui, threadId, input?.taskToolCallId]);
  const presentation = useMemo(() => {
    const anchors = new Map<string, number>();
    const sourceIndices = new Map<string, number>();
    const hostedRuns = new Map<number, RunSummaryRecord[]>();
    const entriesByRun = new Map<
      string,
      { sourceId: string; index: number }[]
    >();
    const userIndices = new Map<string, number>();
    const pendingSources = new Map<string, string>();
    messages.forEach((message, index) => {
      if (message.role === "user") userIndices.set(message.id, index);
      originalIds(message).forEach((id) => {
        if (!sourceIndices.has(id)) sourceIndices.set(id, index);
        if (message.role !== "assistant") return;
        const record = records.sources.get(id);
        if (record && !anchors.has(record.logicalRunId))
          anchors.set(record.logicalRunId, index);
      });
    });
    for (const run of records.runs.values()) {
      if (
        run.userMessageId &&
        records.selectedRunsByUser.get(run.userMessageId) !== run
      )
        continue;
      const index = run.userMessageId
        ? userIndices.get(run.userMessageId)
        : anchors.get(run.logicalRunId);
      if (index === undefined) continue;
      anchors.set(run.logicalRunId, index);
      const hosted = hostedRuns.get(index) ?? [];
      hosted.push(run);
      hostedRuns.set(index, hosted);
    }
    for (const source of records.sources.values()) {
      const index = sourceIndices.get(source.sourceMessageId);
      if (index === undefined) continue;
      const message = messages[index]!;
      const hasActivity = message.content.some((part) => {
        const record = partSource(part, message, records.sources);
        return (
          record?.sourceMessageId === source.sourceMessageId &&
          (part.type === "reasoning" ||
            part.type === "tool-call" ||
            source.classification === "commentary") &&
          !(part.type === "data" && part.name === "run_activity")
        );
      });
      if (!hasActivity) continue;
      const entries = entriesByRun.get(source.logicalRunId) ?? [];
      entries.push({ sourceId: source.sourceMessageId, index });
      entriesByRun.set(source.logicalRunId, entries);
    }
    // Classification arrives after a model response. Keep unclassified sources
    // associated with their run until the server supplies their classification.
    // Regeneration can reuse a user ID, so only its selected run owns this span.
    for (const run of records.selectedRunsByUser.values()) {
      const userIndex = userIndices.get(run.userMessageId!);
      if (run.terminal || userIndex === undefined) continue;
      const entries = entriesByRun.get(run.logicalRunId) ?? [];
      for (let index = userIndex + 1; index < messages.length; index++) {
        const message = messages[index]!;
        if (message.role === "user") break;
        if (
          message.role !== "assistant" ||
          message.content.every(
            (part) => part.type === "data" && part.name === "run_activity",
          )
        )
          continue;
        for (const id of originalIds(message)) {
          if (records.sources.has(id)) continue;
          pendingSources.set(id, run.logicalRunId);
          entries.push({ sourceId: id, index });
        }
      }
      entries.sort((a, b) => a.index - b.index);
      entriesByRun.set(run.logicalRunId, entries);
    }
    const cancelledRuns = new Set<string>();
    for (const message of messages) {
      if (
        message.role !== "assistant" ||
        message.status.type !== "incomplete" ||
        message.status.reason !== "cancelled"
      )
        continue;
      for (const id of originalIds(message)) {
        const runId =
          records.sources.get(id)?.logicalRunId ?? pendingSources.get(id);
        if (runId) cancelledRuns.add(runId);
      }
    }
    // A live text-only source can be shown provisionally while the model is
    // streaming. If it later calls a tool it returns to the process; this is
    // presentation, not an assertion that the run has completed.
    const sourceParts = new Map<
      string,
      {
        hasText: boolean;
        hasTool: boolean;
        hasActivity: boolean;
        observedEnd?: number;
      }
    >();
    const lastSourceByRun = new Map<string, string>();
    for (const message of messages) {
      if (message.role !== "assistant") continue;
      for (const part of message.content) {
        if (part.type === "data" && part.name === "run_activity") continue;
        const partIds = getSourceMessageIds(part);
        const ids = partIds.length ? partIds : originalIds(message);
        if (ids.length !== 1) continue;
        const id = ids[0]!;
        const runId =
          records.sources.get(id)?.logicalRunId ?? pendingSources.get(id);
        if (!runId) continue;
        lastSourceByRun.set(runId, id);
        const details = sourceParts.get(id) ?? {
          hasText: false,
          hasTool: false,
          hasActivity: false,
        };
        if (part.type === "text" && part.text.trim()) {
          details.hasText = true;
          // The joined assistant message can contain several original model
          // responses. Use timing bound to this text's owner, and only fall
          // back to the joined metadata when it has a single owner.
          const source = getExternalStoreMessages<{
            id?: string;
            role?: string;
            type?: string;
            metadata?: { timing?: MessageTiming };
          }>(part).find(
            (item) =>
              item &&
              typeof item === "object" &&
              item.id === id &&
              (item.role === "assistant" || item.type === "ai"),
          );
          const timing =
            source?.metadata?.timing ??
            (originalIds(message).length === 1
              ? message.metadata.timing
              : undefined);
          if (
            timing &&
            Number.isFinite(timing.streamStartTime) &&
            timing.totalStreamTime !== undefined &&
            Number.isFinite(timing.totalStreamTime) &&
            timing.totalStreamTime >= 0 &&
            Number.isFinite(timing.streamStartTime + timing.totalStreamTime)
          )
            details.observedEnd =
              timing.streamStartTime + timing.totalStreamTime;
        }
        if (part.type === "tool-call") details.hasTool = true;
        if (part.type !== "text") details.hasActivity = true;
        sourceParts.set(id, details);
      }
    }
    const candidates = new Map<
      string,
      { sourceId: string; hasActivity: boolean; observedEnd?: number }
    >();
    for (const [runId, sourceId] of lastSourceByRun) {
      const parts = sourceParts.get(sourceId)!;
      const classification = records.sources.get(sourceId)?.classification;
      if (
        parts.hasText &&
        !parts.hasTool &&
        (classification === undefined || classification === "answer")
      )
        candidates.set(runId, {
          sourceId,
          hasActivity: parts.hasActivity,
          observedEnd: parts.observedEnd,
        });
    }
    return {
      anchors,
      hostedRuns,
      entriesByRun,
      pendingSources,
      cancelledRuns,
      candidates,
    };
  }, [messages, records]);
  const latestRun = [...records.runs.values()].at(-1);
  const lastUserIndex = messages.findLastIndex(
    (message) => message.role === "user",
  );
  const candidate =
    latestRun &&
    !latestRun.terminal &&
    !paused &&
    !pending &&
    !error &&
    !presentation.cancelledRuns.has(latestRun.logicalRunId) &&
    (!latestRun.userMessageId ||
      messages[lastUserIndex]?.id === latestRun.userMessageId)
      ? presentation.candidates.get(latestRun.logicalRunId)
      : undefined;
  const previewId =
    candidate && !records.sources.has(candidate.sourceId)
      ? candidate.sourceId
      : undefined;
  const previewSources = useMemo<ReadonlySet<string>>(
    () => new Set(previewId ? [previewId] : []),
    [previewId],
  );
  return useMemo(() => {
    return {
      ...records,
      ...presentation,
      approvalPreviews,
      previewSources,
      answeringSourceId: candidate?.sourceId,
      isRunning,
      pending,
      pendingQuestion,
      paused,
      error,
      isLoading,
      messages,
      lastUserIndex,
      latestRun,
      compactions,
      delegatedTask,
      reportsByMessage,
    };
  }, [
    records,
    presentation,
    approvalPreviews,
    previewSources,
    candidate?.sourceId,
    delegatedTask,
    reportsByMessage,
    isRunning,
    pending,
    pendingQuestion,
    paused,
    error,
    isLoading,
    messages,
    lastUserIndex,
    latestRun,
    compactions,
  ]);
}
type Facts = ReturnType<typeof useDerivedRunFacts>;
const RunFactsContext = createContext<Facts | undefined>(undefined);
const ActivityRunningContext = createContext<boolean | undefined>(undefined);

/** Derived presentation only; the official runtime remains the message owner. */
export function RunActivityFactsProvider({
  children,
  input,
}: PropsWithChildren<{ input?: ActivityScopeInput }>) {
  const facts = useDerivedRunFacts(input);
  return (
    <ToolGroupDisclosureProvider>
      <ActivityRunningContext.Provider value={facts.isRunning}>
        <RunFactsContext.Provider value={facts}>
          {children}
        </RunFactsContext.Provider>
      </ActivityRunningContext.Provider>
    </ToolGroupDisclosureProvider>
  );
}
function useRunFacts() {
  const facts = useContext(RunFactsContext);
  if (!facts) throw new Error("RunActivityFactsProvider is required.");
  return facts;
}
type SegmentScope = {
  sources: Facts["sources"];
  pendingSources: Facts["pendingSources"];
  previewSources: Facts["previewSources"];
  approvalPreviews?: Facts["approvalPreviews"];
  partIndices?: readonly number[];
  sourceId?: string;
  logicalRunId?: string;
  components?: PartComponents;
  outside?: boolean;
  ownedToolCallIds: ReadonlySet<string>;
};
const SegmentContext = createContext<SegmentScope | undefined>(undefined);
const activityGroups = groupPartByType({
  reasoning: ["group-reasoning"],
  "tool-call": ["group-tool"],
  "standalone-tool-call": [],
});
function activityGroupPath(
  part: Parameters<typeof activityGroups>[0],
  context: Parameters<typeof activityGroups>[1],
  messageId: string,
  taskEntries: ReturnType<typeof useTaskIndex>["entries"],
) {
  const path = activityGroups(part, context);
  return path[0] === "group-tool" &&
    part.type === "tool-call" &&
    isDelegationPart(part, messageId, taskEntries)
    ? (["group-task"] as const)
    : path;
}
const RootToolFallback: ToolCallMessagePartComponent = ToolFallbackRouter;
function DefaultReasoningText() {
  return (
    <ReasoningText>
      <MarkdownText />
    </ReasoningText>
  );
}
const Segment = memo(function Segment() {
  const liveRunning = useContext(ActivityRunningContext);
  const scope = useContext(SegmentContext)!;
  const message = useAuiState((state) => state.message);
  const { entries: taskEntries } = useTaskIndex();
  const selectedParts = scope.partIndices
    ? new Set(scope.partIndices.map((index) => message.parts[index]))
    : undefined;
  const components = useMemo<PartComponents>(
    () => ({
      Text: MarkdownText,
      Reasoning: DefaultReasoningText,
      File,
      Image,
      ...scope.components,
      ChainOfThought: undefined,
      tools: { ...scope.components?.tools, Fallback: RootToolFallback },
    }),
    [scope.components],
  );
  const groupBy: React.ComponentProps<
    typeof MessagePrimitive.GroupedParts
  >["groupBy"] = (part, context) => {
    if (selectedParts) {
      if (!selectedParts.has(part)) return ["group-omit"];
      const path = activityGroupPath(part, context, message.id, taskEntries);
      return path[0] === "group-tool" ? [] : path;
    }
    const source = partSource(part, message, scope.sources);
    const ids = getSourceMessageIds(part);
    const pendingId = (ids.length ? ids : originalIds(message)).find((id) =>
      scope.pendingSources.has(id),
    );
    const internal = part.type === "data" && part.name === "run_activity";
    const preview = isPreviewText(part, message, scope.previewSources);
    const activity =
      (pendingId && !preview) ||
      (source &&
        (part.type === "reasoning" ||
          part.type === "tool-call" ||
          source.classification === "commentary"));
    const member = scope.outside
      ? !activity
      : activity &&
        ((source &&
          source.logicalRunId === scope.logicalRunId &&
          source.sourceMessageId === scope.sourceId) ||
          (pendingId &&
            pendingId === scope.sourceId &&
            scope.pendingSources.get(pendingId) === scope.logicalRunId));
    return !member || internal
      ? ["group-omit"]
      : activityGroupPath(part, context, message.id, taskEntries);
  };
  return (
    <ToolUIContextProvider
      liveRunning={liveRunning}
      sources={scope.sources}
      sourceId={scope.sourceId}
      hideInlineApprovalActions
      externallyOwnedApprovalIds={scope.ownedToolCallIds}
      approvalPreviews={scope.approvalPreviews}
    >
      <div
        data-slot="activity-segment"
        className={
          scope.outside || selectedParts
            ? "contents"
            : "flex min-w-0 flex-col gap-3"
        }
      >
        <MessagePrimitive.GroupedParts groupBy={groupBy} indicator="never">
          {({ part, children }) => {
            if (part.type === "group-omit" || part.type === "indicator")
              return <></>;
            if (part.type === "group-task")
              return (
                <TaskGroupContent
                  group={part}
                  contentComponents={components}
                  externallyOwnedToolCallIds={scope.ownedToolCallIds}
                />
              );
            if (part.type === "group-tool")
              return (
                <ToolActivityGroup
                  liveRunning={liveRunning}
                  group={part}
                  source={
                    scope.sourceId
                      ? scope.sources.get(scope.sourceId)
                      : undefined
                  }
                  renderPart={(index) => (
                    <MessagePrimitive.PartByIndex
                      index={index}
                      components={components}
                    />
                  )}
                />
              );
            if (part.type === "group-reasoning")
              return (
                <ReasoningRoot streaming={part.status.type === "running"}>
                  <ReasoningTrigger active={part.status.type === "running"} />
                  <ReasoningContent className="before:pointer-events-none before:absolute before:inset-s-2 before:inset-y-1 before:z-10 before:border-s before:border-border before:content-['']">
                    {children}
                  </ReasoningContent>
                </ReasoningRoot>
              );
            return <MessagePartComponent components={components} />;
          }}
        </MessagePrimitive.GroupedParts>
      </div>
    </ToolUIContextProvider>
  );
});
const entryMessageComponents = { Message: Segment };
const ScopedActivityEntry = memo(function ScopedActivityEntry({
  index,
  ...scopeProps
}: SegmentScope & { index: number }) {
  const {
    sources,
    pendingSources,
    previewSources,
    sourceId,
    partIndices,
    approvalPreviews,
    logicalRunId,
    components,
    ownedToolCallIds,
  } = scopeProps;
  const scope = useMemo(
    () => ({
      sources,
      pendingSources,
      previewSources,
      sourceId,
      partIndices,
      approvalPreviews,
      logicalRunId,
      components,
      ownedToolCallIds,
    }),
    [
      sources,
      pendingSources,
      previewSources,
      sourceId,
      partIndices,
      approvalPreviews,
      logicalRunId,
      components,
      ownedToolCallIds,
    ],
  );
  return (
    <SegmentContext.Provider value={scope}>
      <ThreadPrimitive.MessageByIndex
        index={index}
        components={entryMessageComponents}
      />
    </SegmentContext.Provider>
  );
});
function runIdentity(run: RunSummaryRecord) {
  return JSON.stringify([
    run.threadId,
    run.branchCheckpointId ?? null,
    run.logicalRunId,
  ]);
}
function statusOf(run: RunSummaryRecord, facts: Facts): RunActivityStatus {
  if (
    facts.paused &&
    run.logicalRunId === facts.latestRun?.logicalRunId &&
    (!run.terminal || run.terminal === "cancelled" || run.terminal === "error")
  )
    return "paused";
  if (run.terminal) return run.terminal;
  if (
    run.logicalRunId === facts.latestRun?.logicalRunId &&
    (!run.userMessageId ||
      facts.messages[facts.lastUserIndex]?.id === run.userMessageId)
  ) {
    if (facts.pending) return "requires-action";
    if (facts.error) return "error";
    if (facts.isRunning)
      return facts.answeringSourceId ? "answering" : "running";
  }
  if (facts.cancelledRuns.has(run.logicalRunId)) return "cancelled";
  return "incomplete";
}
const labels: Record<RunActivityStatus, string> = {
  thinking: "正在思考",
  running: "已处理",
  answering: "已处理",
  "requires-action": "等待审批",
  complete: "用时",
  paused: "已暂停",
  cancelled: "已停止",
  incomplete: "用时",
  error: "运行失败",
};
const delegatedActivityStatuses = {
  starting: "running",
  running: "running",
  waiting: "requires-action",
  paused: "paused",
  completed: "complete",
  failed: "error",
  cancelled: "cancelled",
} satisfies Record<DelegatedActivity["status"], RunActivityStatus>;

function DelegatedActivityFrame({
  task,
  error,
}: {
  task: DelegatedActivity;
  error?: unknown;
}) {
  const status = delegatedActivityStatuses[task.status];
  const active = status === "running" || status === "requires-action";
  const elapsed = useTaskElapsed(delegatedTaskTiming(task), active, true);
  return (
    <RunActivity
      status={status}
      statusLabel={labels[status]}
      durationLabel={
        elapsed === undefined ? undefined : formatRunElapsed(elapsed)
      }
      entries={[]}
      open={active}
      onOpenChange={() => {}}
      attention={error ? <RunRequestError error={error} /> : undefined}
    />
  );
}
function RunRequestError({ error }: { error: unknown }) {
  return (
    <p
      role="alert"
      data-slot="run-request-error"
      className="rounded-md border border-[var(--ds-border-danger)] bg-[var(--ds-background-danger)] p-3 text-body-small text-[var(--ds-text-danger)]"
    >
      {error instanceof Error && error.message === "409: leaseExpired"
        ? "插件连接已过期。请确认连接和任务状态后再提交。"
        : "运行失败。请确认任务状态后再试。"}
    </p>
  );
}

function hasRequestError(facts: Facts) {
  const run = facts.latestRun;
  const cancelled =
    run?.terminal === "cancelled" &&
    (!run.userMessageId ||
      facts.messages[facts.lastUserIndex]?.id === run.userMessageId);
  return (
    Boolean(facts.error) &&
    !cancelled &&
    !facts.isRunning &&
    !facts.isLoading &&
    !facts.pending
  );
}
function ActivityFrame({
  run,
  facts,
  disclosure,
  contentComponents,
  ownedToolCallIds = EMPTY_OWNERS,
}: {
  run: RunSummaryRecord;
  facts: Facts;
  disclosure: RunActivityDisclosure;
  contentComponents?: PartComponents;
  ownedToolCallIds?: ReadonlySet<string>;
}) {
  const status = statusOf(run, facts);
  const startedAt = Date.parse(run.startedAt);
  const observedEnd = facts.candidates.get(run.logicalRunId)?.observedEnd;
  const completedAt = run.terminalAt
    ? Date.parse(run.terminalAt)
    : status === "incomplete" &&
        observedEnd !== undefined &&
        observedEnd >= startedAt
      ? observedEnd
      : undefined;
  const timing = {
    startedAt,
    ...(completedAt !== undefined ? { completedAt } : {}),
  };
  const lockedOpen = status === "running" || status === "requires-action";
  const active = lockedOpen || status === "answering";
  const elapsed = useTaskElapsed(timing, active, status === "incomplete");
  // A settled run has its own disclosure state.
  const identity = run.terminalAt
    ? JSON.stringify([runIdentity(run), run.terminalAt])
    : status === "answering"
      ? JSON.stringify([
          runIdentity(run),
          "answering",
          facts.candidates.get(run.logicalRunId)?.sourceId,
        ])
      : runIdentity(run);
  const toolUIs = useAuiState((state) => state.tools.toolUIs);
  const { entries: taskEntries } = useTaskIndex();
  const readOnly = useThreadReadOnly();
  const live = useContext(ActivityRunningContext) ?? false;
  const entries = useMemo(() => {
    const sourcesByIndex = new Map<number, Set<string>>();
    for (const { sourceId, index } of facts.entriesByRun.get(
      run.logicalRunId,
    ) ?? []) {
      if (
        facts.previewSources.has(sourceId) &&
        !facts.candidates.get(run.logicalRunId)?.hasActivity
      )
        continue;
      const sources = sourcesByIndex.get(index) ?? new Set<string>();
      sources.add(sourceId);
      sourcesByIndex.set(index, sources);
    }
    type Entry = {
      index: number;
      sourceId: string;
      partIndex: number;
      tool?: PresentationPart;
    };
    type Row = {
      id: string;
      kind: "tool" | "commentary" | "task";
      entries: Entry[];
      sealed: boolean;
    };
    const rows: Row[] = [];
    for (const [index, owners] of [...sourcesByIndex].sort(
      ([a], [b]) => a - b,
    )) {
      const message = facts.messages[index]!;
      message.parts.forEach((part, partIndex) => {
        if (
          (part.type === "data" && part.name === "run_activity") ||
          isPreviewText(part, message, facts.previewSources)
        )
          return;
        const source = partSource(part, message, facts.sources);
        const ids = getSourceMessageIds(part);
        const pendingId = (ids.length ? ids : originalIds(message)).find(
          (id) => facts.pendingSources.get(id) === run.logicalRunId,
        );
        const sourceId =
          source?.logicalRunId === run.logicalRunId &&
          (part.type === "tool-call" ||
            part.type === "reasoning" ||
            source.classification === "commentary")
            ? source.sourceMessageId
            : pendingId;
        if (!sourceId || !owners.has(sourceId)) return;
        const [group] = activityGroupPath(
          part,
          { toolUIs },
          message.id,
          taskEntries,
        );
        const isTask = group === "group-task";
        const groupedTool = part.type === "tool-call" && group === "group-tool";
        const kind = isTask
          ? "task"
          : groupedTool || part.type === "reasoning"
            ? "tool"
            : "commentary";
        let row = rows.at(-1);
        if (kind !== "tool" || row?.kind !== "tool") {
          row = {
            id: JSON.stringify([sourceId, index, partIndex]),
            kind,
            entries: [],
            sealed: true,
          };
          rows.push(row);
        }
        row.sealed &&= facts.sources.has(sourceId);
        const tool = groupedTool
          ? !readOnly && ownedToolCallIds.has(part.toolCallId)
            ? { ...part, status: { type: "requires-action" } }
            : part
          : undefined;
        row.entries.push({ index, sourceId, partIndex, tool });
      });
    }
    function renderEntries(entries: readonly Entry[]) {
      const slices: { index: number; sourceId: string; indices: number[] }[] =
        [];
      for (const { index, sourceId, partIndex } of entries) {
        let slice = slices.at(-1);
        if (
          slice?.index !== index ||
          slice.sourceId !== sourceId ||
          slice.indices.at(-1) !== partIndex - 1
        ) {
          slice = { index, sourceId, indices: [] };
          slices.push(slice);
        }
        slice.indices.push(partIndex);
      }
      return slices.map(({ index, sourceId, indices }) => (
        <ScopedActivityEntry
          key={JSON.stringify([sourceId, index, indices[0]])}
          index={index}
          partIndices={indices}
          sources={facts.sources}
          pendingSources={facts.pendingSources}
          previewSources={facts.previewSources}
          approvalPreviews={facts.approvalPreviews}
          sourceId={sourceId}
          logicalRunId={run.logicalRunId}
          components={contentComponents}
          ownedToolCallIds={ownedToolCallIds}
        />
      ));
    }
    return rows.map(({ id, kind, entries, sealed }) => {
      const tools = entries.flatMap(({ tool }) => (tool ? [tool] : []));
      const descriptors = [
        ...new Set(entries.map(({ sourceId }) => sourceId)),
      ].flatMap((sourceId) => facts.sources.get(sourceId)?.toolDisplays ?? []);
      return {
        id,
        kind: kind === "task" ? ("tool" as const) : kind,
        task: kind === "task",
        label: "",
        content:
          kind === "tool" && tools.length > 0 ? (
            <ActivityToolGroup
              parts={tools}
              descriptors={descriptors}
              live={live}
              sealed={sealed}
              identity={JSON.stringify([runIdentity(run), id])}
            >
              {partitionRepeatedToolCalls(
                entries,
                ({ tool }) => tool?.toolName,
              ).flatMap(({ entries, repeated }) => {
                const content = renderEntries(entries);
                if (!repeated) return content;
                const parts = entries.map(({ tool }) => tool!);
                return [
                  <RepeatedToolCalls
                    key={parts[0]!.toolCallId}
                    parts={parts}
                    descriptors={descriptors}
                    live={live}
                  >
                    {content}
                  </RepeatedToolCalls>,
                ];
              })}
            </ActivityToolGroup>
          ) : (
            renderEntries(entries)
          ),
      };
    });
  }, [
    facts,
    run,
    toolUIs,
    taskEntries,
    readOnly,
    ownedToolCallIds,
    contentComponents,
    live,
  ]);
  return (
    <RunActivity
      status={status}
      statusLabel={
        status === "requires-action" && facts.pendingQuestion
          ? "等待回答"
          : labels[status]
      }
      durationLabel={
        elapsed === undefined
          ? status === "incomplete"
            ? "—"
            : undefined
          : formatRunElapsed(elapsed)
      }
      entries={[
        ...facts.compactions
          .filter((record) => record.runId === run.logicalRunId)
          .map((record) => ({
            id: `compaction:${record.requestSequence}`,
            kind: "tool" as const,
            label: "压缩上下文",
            content: <ContextCompaction record={record} />,
          })),
        ...entries,
      ]}
      attention={
        hasRequestError(facts) &&
        run === facts.latestRun &&
        (!run.userMessageId ||
          facts.messages[facts.lastUserIndex]?.id === run.userMessageId) ? (
          <RunRequestError error={facts.error} />
        ) : undefined
      }
      open={
        lockedOpen ||
        disclosure.isOpen(
          identity,
          facts.latestRun === run && entries.some((entry) => entry.task),
        )
      }
      onOpenChange={(open) => {
        if (!lockedOpen) disclosure.setOpen(identity, open);
      }}
    />
  );
}

export const RootAssistantMessage = memo(function RootAssistantMessage({
  contentComponents,
  disclosure,
  externallyOwnedToolCallIds = EMPTY_OWNERS,
}: {
  contentComponents?: PartComponents;
  disclosure: RunActivityDisclosure;
  externallyOwnedToolCallIds?: ReadonlySet<string>;
}) {
  const facts = useRunFacts();
  const messageIndex = useAuiState((state) => state.message.index);
  const message = useAuiState((state) => state.message);
  const hosted = facts.hostedRuns.get(messageIndex) ?? [];
  const scope = useMemo(
    () => ({
      sources: facts.sources,
      pendingSources: facts.pendingSources,
      previewSources: facts.previewSources,
      components: contentComponents,
      outside: true,
      ownedToolCallIds: externallyOwnedToolCallIds,
    }),
    [
      facts.sources,
      facts.pendingSources,
      facts.previewSources,
      contentComponents,
      externallyOwnedToolCallIds,
    ],
  );
  const hasOutside = useMemo(
    () =>
      message.content.some((part) => {
        if (part.type === "data" && part.name === "run_activity") return false;
        const source = partSource(part, message, facts.sources);
        const ids = getSourceMessageIds(part);
        if (isPreviewText(part, message, facts.previewSources)) return true;
        if (
          (ids.length ? ids : originalIds(message)).some((id) =>
            facts.pendingSources.has(id),
          )
        )
          return false;
        return (
          !source ||
          !(
            part.type === "reasoning" ||
            part.type === "tool-call" ||
            source.classification === "commentary"
          )
        );
      }),
    [message, facts.sources, facts.pendingSources, facts.previewSources],
  );
  const reports = facts.reportsByMessage.get(message.id);
  const confirmedAnswers = message.content.flatMap((part) => {
    if (part.type !== "tool-call" || part.toolName !== "request_user_input")
      return [];
    const history = readUserInputHistory(part.artifact);
    return history ? [history] : [];
  });
  if (
    !hasOutside &&
    hosted.length === 0 &&
    !reports?.length &&
    !confirmedAnswers.length
  )
    return null;
  return (
    <AssistantMessageShell>
      {hosted.map((run) => (
        <ActivityFrame
          key={runIdentity(run)}
          run={run}
          facts={facts}
          disclosure={disclosure}
          contentComponents={contentComponents}
          ownedToolCallIds={externallyOwnedToolCallIds}
        />
      ))}
      {confirmedAnswers.map((history) => (
        <UserInputAnswerBubble key={history.requestId} history={history} />
      ))}
      <SegmentContext.Provider value={scope}>
        <Segment />
      </SegmentContext.Provider>
      {reports?.map((report) => (
        <DelegatedReportNotice
          key={report.time}
          name={facts.delegatedTask?.roleName}
        />
      ))}
    </AssistantMessageShell>
  );
});

/** The original user-message scope owns the turn's stable visual position. */
export function RootUserMessage({
  disclosure,
  contentComponents,
  externallyOwnedToolCallIds = EMPTY_OWNERS,
}: {
  disclosure: RunActivityDisclosure;
  contentComponents?: PartComponents;
  externallyOwnedToolCallIds?: ReadonlySet<string>;
}) {
  const facts = useRunFacts();
  const index = useAuiState((state) => state.message.index);
  const questionReply = useAuiState((state) =>
    readUserInputHistory(state.message.metadata?.custom?.user_input_reply),
  );
  const hosted = facts.hostedRuns.get(index) ?? [];
  const delegatedTask =
    index === facts.lastUserIndex && hosted.length === 0
      ? facts.delegatedTask
      : undefined;
  const pending =
    index === facts.lastUserIndex &&
    !delegatedTask &&
    facts.isRunning &&
    hosted.length === 0;
  return (
    <>
      {questionReply ? (
        <UserInputAnswerBubble history={questionReply} />
      ) : (
        <UserMessage />
      )}
      {delegatedTask && (
        <DelegatedActivityFrame
          task={delegatedTask}
          error={hasRequestError(facts) ? facts.error : undefined}
        />
      )}
      {hosted.map((run) => (
        <ActivityFrame
          key={runIdentity(run)}
          run={run}
          facts={facts}
          disclosure={disclosure}
          contentComponents={contentComponents}
          ownedToolCallIds={externallyOwnedToolCallIds}
        />
      ))}
      {pending && <PendingActivity />}
      {index === facts.lastUserIndex &&
        !delegatedTask &&
        hosted.length === 0 &&
        (!facts.latestRun || !!facts.latestRun.userMessageId) &&
        hasRequestError(facts) && (
          <RunActivity
            status="error"
            statusLabel="运行失败"
            entries={[]}
            open={false}
            onOpenChange={() => {}}
            attention={<RunRequestError error={facts.error} />}
          />
        )}
    </>
  );
}

function PendingActivity() {
  return (
    <RunActivity
      status="thinking"
      statusLabel="正在思考"
      entries={[]}
      open
      onOpenChange={() => {}}
    />
  );
}
export function RunActivityHost({
  children,
  disclosure,
}: PropsWithChildren<{ disclosure: RunActivityDisclosure }>) {
  const facts = useRunFacts();
  const run = facts.latestRun;
  return (
    <>
      {run && !run.userMessageId && !facts.anchors.has(run.logicalRunId) && (
        <ActivityFrame run={run} facts={facts} disclosure={disclosure} />
      )}
      {!run && facts.lastUserIndex < 0 && hasRequestError(facts) && (
        <RunActivity
          status="error"
          statusLabel="运行失败"
          entries={[]}
          open={false}
          onOpenChange={() => {}}
          attention={<RunRequestError error={facts.error} />}
        />
      )}
      {children}
    </>
  );
}

export function ChatTranscript({
  disclosure,
  activityInput,
  externallyOwnedToolCallIds = EMPTY_OWNERS,
  components,
  ...props
}: ThreadProps & {
  disclosure: RunActivityDisclosure;
  activityInput?: ActivityScopeInput;
  externallyOwnedToolCallIds?: ReadonlySet<string>;
}) {
  const shared = useMemo(
    () => ({
      ...components,
      ComposerContextUsage: activityInput ? undefined : ComposerContextUsage,
      UserMessage: RootUserMessage,
      AssistantMessage: RootAssistantMessage,
      UserMessageProps: { disclosure, externallyOwnedToolCallIds },
      AssistantMessageProps: { disclosure, externallyOwnedToolCallIds },
    }),
    [activityInput, components, disclosure, externallyOwnedToolCallIds],
  );
  return (
    <RunActivityFactsProvider input={activityInput}>
      <Thread {...props} components={shared} />
    </RunActivityFactsProvider>
  );
}
