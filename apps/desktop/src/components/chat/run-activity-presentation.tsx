"use client";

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
  type ThreadMessage,
  type ToolCallMessagePartComponent,
} from "@assistant-ui/react";
import { MessagePartComponent } from "@assistant-ui/core/react";
import {
  useLangChainState,
  useLangChainStream,
  useLangChainInterrupts,
} from "@assistant-ui/react-langchain";
import {
  RunActivity,
  type RunActivityStatus,
} from "@/components/assistant-ui/elements/run-activity";
import { TaskTray } from "@/components/assistant-ui/elements/agent-status.aui";
import { AssistantMessageShell } from "@/components/assistant-ui/elements/thread.aui";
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
  ToolGroupRoot,
  ToolGroupTrigger,
  ToolGroupContent,
} from "@/components/assistant-ui/elements/tool-group.aui";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import {
  formatElapsed,
  useTaskElapsed,
} from "@/components/assistant-ui/utils/task";
import { TaskGroupContent, type PartComponents } from "./task-presentation";
import {
  getSourceMessageIds,
  parseRunActivityRecord,
} from "@/lib/agent-server/run-activity-contract";
import type {
  RunSummaryRecord,
  SourceActivityRecord,
} from "@/lib/agent-server/generated/presentation-contract";

export type RunActivityDisclosure = {
  isOpen(identity: string): boolean;
  setOpen(identity: string, open: boolean): void;
};
export function useRunActivityDisclosure(): RunActivityDisclosure {
  const [choices, setChoices] = useState<ReadonlyMap<string, boolean>>(
    new Map(),
  );
  const setOpen = useCallback(
    (identity: string, open: boolean) =>
      setChoices((previous) => new Map(previous).set(identity, open)),
    [],
  );
  return useMemo(
    () => ({
      isOpen: (identity: string) => choices.get(identity) ?? false,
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
function useDerivedRunFacts() {
  const ui = useLangChainState<readonly unknown[]>("ui", EMPTY_UI);
  const threadId = useLangChainStream()?.threadId;
  const messages = useAuiState((state) => state.thread.messages);
  const isRunning = useAuiState((state) => state.thread.isRunning);
  const pending = useLangChainInterrupts().length > 0;
  const records = useMemo(() => {
    const runs = new Map<string, RunSummaryRecord>();
    const sources = new Map<string, SourceActivityRecord>();
    for (const item of ui) {
      if (!item || typeof item !== "object") continue;
      const raw = item as { name?: unknown; props?: unknown };
      if (raw.name !== "run_activity") continue;
      const record = parseRunActivityRecord(raw.props);
      if (!record || (threadId && record.threadId !== threadId)) continue;
      if (record.recordKind === "run") runs.set(record.logicalRunId, record);
      else if (record.recordKind === "source")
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
    return { runs, sources };
  }, [ui, threadId]);
  const presentation = useMemo(() => {
    const anchors = new Map<string, number>();
    const sourceIndices = new Map<string, number>();
    const hostedRuns = new Map<number, RunSummaryRecord[]>();
    const entriesByRun = new Map<
      string,
      { sourceId: string; index: number }[]
    >();
    messages.forEach((message, index) => {
      originalIds(message).forEach((id) => {
        if (!sourceIndices.has(id)) sourceIndices.set(id, index);
        if (message.role !== "assistant") return;
        const record = records.sources.get(id);
        if (record && !anchors.has(record.logicalRunId))
          anchors.set(record.logicalRunId, index);
      });
    });
    for (const run of records.runs.values()) {
      const index = anchors.get(run.logicalRunId);
      if (index === undefined) continue;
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
    return { anchors, hostedRuns, entriesByRun };
  }, [messages, records]);
  return useMemo(
    () => ({
      ...records,
      ...presentation,
      isRunning,
      pending,
      latestRun: [...records.runs.values()].at(-1),
    }),
    [records, presentation, isRunning, pending],
  );
}
type Facts = ReturnType<typeof useDerivedRunFacts>;
const RunFactsContext = createContext<Facts | undefined>(undefined);

/** Derived presentation only; the official runtime remains the message owner. */
export function RunActivityFactsProvider({ children }: PropsWithChildren) {
  const facts = useDerivedRunFacts();
  return (
    <RunFactsContext.Provider value={facts}>
      {children}
    </RunFactsContext.Provider>
  );
}
function useRunFacts() {
  const facts = useContext(RunFactsContext);
  if (!facts) throw new Error("RunActivityFactsProvider is required.");
  return facts;
}
type SegmentScope = {
  sources: Facts["sources"];
  sourceId?: string;
  logicalRunId?: string;
  components?: PartComponents;
  outside?: boolean;
  ownedToolCallIds: ReadonlySet<string>;
};
const SegmentContext = createContext<SegmentScope | undefined>(undefined);
const activityGroups = groupPartByType({
  reasoning: ["group-reasoning"],
  "tool-call:task": ["group-task"],
  "tool-call": ["group-tool"],
  "standalone-tool-call": [],
});
const RootToolFallback: ToolCallMessagePartComponent = (part) => {
  const scope = useContext(SegmentContext)!;
  if (!scope.ownedToolCallIds.has(part.toolCallId))
    return <ToolFallback {...part} />;
  return (
    <ToolFallback.Root defaultOpen={part.status.type === "requires-action"}>
      <ToolFallback.Trigger toolName={part.toolName} status={part.status} />
      <ToolFallback.Content>
        <ToolFallback.Error status={part.status} />
        <ToolFallback.Args argsText={part.argsText} />
        <ToolFallback.Result result={part.result} />
      </ToolFallback.Content>
    </ToolFallback.Root>
  );
};
function DefaultReasoningText() {
  return (
    <ReasoningText>
      <MarkdownText />
    </ReasoningText>
  );
}
const Segment = memo(function Segment() {
  const scope = useContext(SegmentContext)!;
  const message = useAuiState((state) => state.message);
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
    const source = partSource(part, message, scope.sources);
    const internal = part.type === "data" && part.name === "run_activity";
    const activity =
      source &&
      (part.type === "reasoning" ||
        part.type === "tool-call" ||
        source.classification === "commentary");
    const member = scope.outside
      ? !activity
      : activity &&
        source?.logicalRunId === scope.logicalRunId &&
        source.sourceMessageId === scope.sourceId;
    return !member || internal ? ["group-omit"] : activityGroups(part, context);
  };
  return (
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
            <ToolGroupRoot variant="ghost">
              <ToolGroupTrigger
                count={part.indices.length}
                active={part.status.type === "running"}
              />
              <ToolGroupContent>{children}</ToolGroupContent>
            </ToolGroupRoot>
          );
        if (part.type === "group-reasoning")
          return (
            <ReasoningRoot streaming={part.status.type === "running"}>
              <ReasoningTrigger active={part.status.type === "running"} />
              <ReasoningContent>{children}</ReasoningContent>
            </ReasoningRoot>
          );
        return <MessagePartComponent components={components} />;
      }}
    </MessagePrimitive.GroupedParts>
  );
});
const entryMessageComponents = { Message: Segment };
const ScopedActivityEntry = memo(function ScopedActivityEntry({
  index,
  ...scopeProps
}: SegmentScope & { index: number }) {
  const { sources, sourceId, logicalRunId, components, ownedToolCallIds } =
    scopeProps;
  const scope = useMemo(
    () => ({ sources, sourceId, logicalRunId, components, ownedToolCallIds }),
    [sources, sourceId, logicalRunId, components, ownedToolCallIds],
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
  if (run.terminal) return run.terminal;
  if (run.logicalRunId === facts.latestRun?.logicalRunId) {
    if (facts.pending) return "requires-action";
    if (facts.isRunning) return "running";
  }
  return "incomplete";
}
const labels: Record<RunActivityStatus, string> = {
  running: "正在运行",
  "requires-action": "等待审批",
  complete: "已完成",
  cancelled: "已停止",
  incomplete: "运行中断",
  error: "运行失败",
};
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
  const timing = {
    startedAt: Date.parse(run.startedAt),
    ...(run.terminalAt ? { completedAt: Date.parse(run.terminalAt) } : {}),
  };
  const elapsed = useTaskElapsed(timing, status === "running");
  const identity = runIdentity(run);
  const entries = useMemo(
    () =>
      (facts.entriesByRun.get(run.logicalRunId) ?? []).map(
        ({ sourceId, index }) => ({
          id: sourceId,
          kind: "commentary" as const,
          label: "运行过程",
          content: (
            <ScopedActivityEntry
              index={index}
              sources={facts.sources}
              sourceId={sourceId}
              logicalRunId={run.logicalRunId}
              components={contentComponents}
              ownedToolCallIds={ownedToolCallIds}
            />
          ),
        }),
      ),
    [
      facts.entriesByRun,
      facts.sources,
      run.logicalRunId,
      contentComponents,
      ownedToolCallIds,
    ],
  );
  return (
    <RunActivity
      status={status}
      statusLabel={labels[status]}
      durationLabel={elapsed === undefined ? undefined : formatElapsed(elapsed)}
      entries={entries}
      open={disclosure.isOpen(identity)}
      onOpenChange={(open) => disclosure.setOpen(identity, open)}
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
  const hosted = facts.hostedRuns.get(messageIndex) ?? [];
  const scope = useMemo(
    () => ({
      sources: facts.sources,
      components: contentComponents,
      outside: true,
      ownedToolCallIds: externallyOwnedToolCallIds,
    }),
    [facts.sources, contentComponents, externallyOwnedToolCallIds],
  );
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
      <SegmentContext.Provider value={scope}>
        <Segment />
      </SegmentContext.Provider>
    </AssistantMessageShell>
  );
});
export function RunActivityHost({
  children,
  disclosure,
}: PropsWithChildren<{ disclosure: RunActivityDisclosure }>) {
  const facts = useRunFacts();
  const run = facts.latestRun;
  return (
    <>
      {run && !facts.anchors.has(run.logicalRunId) && (
        <ActivityFrame run={run} facts={facts} disclosure={disclosure} />
      )}
      <TaskTray />
      {children}
    </>
  );
}
