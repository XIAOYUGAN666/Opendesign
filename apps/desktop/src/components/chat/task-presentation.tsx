"use client";
import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ComponentProps,
} from "react";
import {
  MessagePrimitive,
  ReadonlyThreadProvider,
  useExternalMessageConverter,
  useAuiState,
  type ThreadMessage,
  type ToolCallMessagePartComponent,
} from "@assistant-ui/react";
import {
  useLangChainState,
  useLangChainStream,
  useLangChainSubagents,
  convertLangChainBaseMessage,
  type LangChainBaseMessage,
} from "@assistant-ui/react-langchain";
import {
  formatElapsed,
  useTaskElapsed,
} from "@/components/assistant-ui/utils/task";
import { ThreadItemLoader } from "./thread-item-loader";
import { ThreadLoadSkeleton } from "./thread-load-view";
import { useMessages } from "@langchain/react";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Button } from "@/components/ui/button";
import { ToolCallFrame } from "@/components/assistant-ui/elements/tool-ui/tool-call-frame";
import { ToolFallbackRouter } from "@/components/assistant-ui/elements/tool-ui/tool-fallback-router";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import {
  findKnowledgeSourceStatus,
  KnowledgeContextView,
  KnowledgeDeliveryView,
  parseKnowledgeDelivery,
  parseKnowledgeContext,
} from "./knowledge-context";
import {
  type TaskSelection,
  taskSelectionKey,
  useSidePanel,
} from "./sidepanel/sidepanel-context";
import type { ReactNode } from "react";
export type PartComponents = NonNullable<
  ComponentProps<typeof MessagePrimitive.Parts>["components"]
>;
type Snapshot =
  ReturnType<typeof useLangChainSubagents> extends ReadonlyMap<string, infer T>
    ? T
    : never;
type Entry = {
  snapshot: Snapshot;
  selection: TaskSelection;
  ordinal: number;
  summary?: TaskSessionSummary;
};
import type {
  TaskSessionSummary,
  TaskSessionTranscript,
} from "@/lib/agent-server/generated/presentation-contract";
import Ajv2020 from "ajv/dist/2020";
import presentationSchema from "@/lib/agent-server/generated/presentation-contract.schema.json";
const sessionValidator = new Ajv2020({ strict: false, validateFormats: false });
const validSummary = sessionValidator.compile<TaskSessionSummary>({
  $defs: presentationSchema.$defs,
  $ref: "#/$defs/TaskSessionSummary",
});
const validTranscript = sessionValidator.compile<TaskSessionTranscript>({
  $defs: presentationSchema.$defs,
  $ref: "#/$defs/TaskSessionTranscript",
});
type TaskIndex = {
  running?: boolean;
  phase: "loading" | "unavailable" | "ready";
  entries: readonly Entry[];
};
const IndexContext = createContext<TaskIndex>({
  phase: "loading",
  entries: [],
});
function projectTaskIndex(
  agents: ReturnType<typeof useLangChainSubagents>,
  stream: ReturnType<typeof useLangChainStream>,
  owner: ReturnType<typeof useSidePanel>["owner"],
): TaskIndex {
  if (
    !stream ||
    stream.isThreadLoading ||
    stream.threadId !== (owner.remoteId ?? owner.threadId)
  )
    return { phase: "loading", entries: [] };
  const owners = new Map<string, string>();
  const ordered: string[] = [];
  for (const message of stream.messages) {
    const calls = "tool_calls" in message ? message.tool_calls : undefined;
    if (!Array.isArray(calls)) continue;
    for (const call of calls) {
      if (!agents.has(call.id)) {
        if (call.name === "task")
          return {
            phase: stream.isLoading ? "loading" : "unavailable",
            entries: [],
          };
        continue;
      }
      if (owners.has(call.id) && owners.get(call.id) !== message.id)
        return { phase: "unavailable", entries: [] };
      owners.set(call.id, message.id ?? "");
      if (!ordered.includes(call.id)) ordered.push(call.id);
    }
  }
  const entries: Entry[] = [];
  for (const id of ordered) {
    const snapshot = agents.get(id)!;
    if (!owners.get(id)) return { phase: "unavailable", entries: [] };
    entries.push({
      snapshot,
      ordinal: entries.length + 1,
      selection: {
        connectionKey: owner.connectionKey,
        threadId: stream.threadId!,
        ownerMessageId: owners.get(id)!,
        parentTaskIds: [],
        toolCallId: id,
      },
    });
  }
  // Nested calls keep their actual discovery parent chain; never infer namespace IDs.
  for (const snapshot of agents.values()) {
    if (!snapshot.parentId) continue;
    const parent = entries.find((e) => e.snapshot.id === snapshot.parentId);
    if (!parent) continue;
    entries.push({
      snapshot,
      ordinal: entries.length + 1,
      selection: {
        ...parent.selection,
        parentTaskIds: [...parent.selection.parentTaskIds, parent.snapshot.id],
        toolCallId: snapshot.id,
      },
    });
  }
  return { phase: "ready", entries };
}
export function TaskPresentationProvider({
  children,
}: {
  children: ReactNode;
}) {
  const agents = useLangChainSubagents();
  const stream = useLangChainStream();
  const panel = useSidePanel();
  const [stored, setStored] = useState<{
    threadId: string;
    connectionKey: string;
    records: TaskSessionSummary[];
  }>();
  const storeClient = stream?.client?.store;
  const threadId = stream?.threadId;
  const threadLoading = stream?.isThreadLoading;
  const parentRunning = useAuiState((s) => s.thread.isRunning);
  const expectedCallsKey = JSON.stringify([...agents.keys()]);
  const messageCount = stream?.messages.length;
  const connectionKey = panel.owner.connectionKey;
  useEffect(() => {
    if (!storeClient || !threadId || threadLoading) return;
    // Ignore stale finite reads instead of aborting SDK requests during React
    // effect remounts; the connection owner handles transport cancellation.
    let current = true;
    const expectedCalls = JSON.parse(expectedCallsKey) as string[];
    let timer: ReturnType<typeof setTimeout>;
    let attempts = 0;
    async function read() {
      if (!parentRunning) attempts++;
      const recordsSettled = new Set<string>();
      try {
        const records: TaskSessionSummary[] = [];
        for (let offset = 0; ; offset += 100) {
          const page = await storeClient!.searchItems(
            ["task-sessions", threadId!],
            {
              filter: { kind: "summary" },
              limit: 100,
              offset,
            },
          );
          for (const item of page.items)
            if (validSummary(item.value) && item.value.threadId === threadId) {
              records.push(item.value);
              if (item.value.terminal)
                recordsSettled.add(item.value.toolCallId);
            }
          if (page.items.length < 100) break;
        }
        if (current)
          setStored({
            threadId: threadId!,
            connectionKey,
            records,
          });
      } catch {
        /* The view stays unconfirmed if its projection cannot be read. */
      }
      if (
        current &&
        (parentRunning ||
          (attempts < 15 &&
            expectedCalls.some((id) => !recordsSettled.has(id))))
      )
        timer = setTimeout(read, 1000);
    }
    void read();
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [
    storeClient,
    threadId,
    threadLoading,
    parentRunning,
    messageCount,
    connectionKey,
    expectedCallsKey,
  ]);
  const index = useMemo(() => {
    const projected = projectTaskIndex(agents, stream, panel.owner);
    const records =
      stored?.threadId === stream?.threadId &&
      stored?.connectionKey === panel.owner.connectionKey
        ? [...stored.records].sort(
            (a, b) => Date.parse(b.startedAt) - Date.parse(a.startedAt),
          )
        : [];
    return {
      ...projected,
      running: parentRunning,
      entries: projected.entries.map((entry) => ({
        ...entry,
        summary: records.find(
          (record) =>
            record.toolCallId === entry.snapshot.id &&
            record.ownerMessageId === entry.selection.ownerMessageId,
        ),
      })),
    };
  }, [agents, stream, panel.owner, stored, parentRunning]);
  useEffect(() => {
    if (
      index.phase === "ready" &&
      panel.selection &&
      !index.entries.some(
        (e) =>
          taskSelectionKey(e.selection) === taskSelectionKey(panel.selection!),
      )
    )
      panel.clearSelection();
  }, [index, panel]);
  return (
    <IndexContext.Provider value={index}>{children}</IndexContext.Provider>
  );
}
export const useTaskIndex = () => useContext(IndexContext);
function TaskRow({ entry, onSelect }: { entry: Entry; onSelect: () => void }) {
  const { snapshot, ordinal, summary } = entry;
  const index = useTaskIndex();
  const parentRunning = !!index.running;
  const panel = useSidePanel();
  const selected =
    panel.selection &&
    taskSelectionKey(panel.selection) === taskSelectionKey(entry.selection);
  const running =
    !summary?.terminal && snapshot.status === "running" && parentRunning;
  const timing = summary
    ? {
        startedAt: Date.parse(summary.startedAt),
        ...(summary.terminalAt
          ? { completedAt: Date.parse(summary.terminalAt) }
          : {}),
      }
    : undefined;
  const elapsed = useTaskElapsed(timing, running, true);
  return (
    <li>
      <Button
        variant="ghost"
        aria-pressed={!!selected}
        className="h-auto w-full justify-start gap-2 py-2 text-left"
        onClick={onSelect}
      >
        {running ? (
          <ThreadItemLoader aria-label="子智能体运行中" />
        ) : (
          <span
            aria-hidden="true"
            className={
              summary?.terminal === "error" || snapshot.status === "error"
                ? "text-destructive"
                : "text-primary"
            }
          >
            ●
          </span>
        )}
        <span className="min-w-0 flex-1">
          <span className="block truncate">
            {snapshot.name} · 调用 {ordinal}
          </span>
          <span className="line-clamp-2 whitespace-normal text-xs text-muted-foreground">
            {snapshot.taskInput || "任务描述未提供"}
          </span>
        </span>
        <span className="shrink-0 text-right text-xs">
          <span className="block">
            {summary?.terminal === "cancelled"
              ? "已取消"
              : summary?.terminal === "error"
                ? "运行失败"
                : summary?.terminal === "complete"
                  ? "已完成"
                  : snapshot.status === "error"
                    ? "运行失败"
                    : running
                      ? "运行中"
                      : "状态未确认"}
          </span>
          {elapsed !== undefined && <span>{formatElapsed(elapsed)}</span>}
        </span>
      </Button>
    </li>
  );
}
export function SubagentSelector() {
  const index = useTaskIndex();
  const panel = useSidePanel();
  const [open, setOpen] = useState(false);
  const parentRunning = !!index.running;
  const running =
    parentRunning &&
    index.entries.some(
      (entry) =>
        !entry.summary?.terminal && entry.snapshot.status === "running",
    );
  if (
    index.phase === "loading" ||
    (index.phase === "ready" && !index.entries.length)
  )
    return null;
  if (index.phase === "unavailable")
    return (
      <span className="text-xs text-muted-foreground">
        子智能体记录暂不可用
      </span>
    );
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        render={
          <Button
            variant="ghost"
            size="sm"
            aria-label={`${index.entries.length} 个子智能体`}
            data-subagent-selector-trigger
          />
        }
      >
        {running ? (
          <ThreadItemLoader aria-label="子智能体运行中" />
        ) : (
          <span aria-hidden="true">●</span>
        )}
        {index.entries.length} 个子智能体
      </PopoverTrigger>
      <PopoverContent align="end" className="w-96 max-w-[calc(100vw-2rem)] p-1">
        <ul
          aria-label="子智能体调用"
          className="max-h-[min(24rem,var(--available-height))] overflow-auto"
        >
          {index.entries.map((entry) => (
            <TaskRow
              key={taskSelectionKey(entry.selection)}
              entry={entry}
              onSelect={() => {
                panel.selectTask(entry.selection);
                setOpen(false);
              }}
            />
          ))}
        </ul>
      </PopoverContent>
    </Popover>
  );
}
function TaskOpenButton({ entry }: { entry: Entry }) {
  const panel = useSidePanel();
  return (
    <Button
      variant="ghost"
      size="sm"
      onClick={() => panel.selectTask(entry.selection)}
    >
      查看只读子会话
    </Button>
  );
}
export function TaskToolUI(
  props: ComponentProps<ToolCallMessagePartComponent>,
) {
  const agents = useLangChainSubagents();
  const stream = useLangChainStream();
  const index = useTaskIndex();
  const entry = index.entries.find(
    (item) => item.selection.toolCallId === props.toolCallId,
  );
  const summary = entry?.summary;
  const knowledgeTask =
    props.toolName === "task" &&
    (props.args.subagent_type === "knowledge-researcher" ||
      agents.get(props.toolCallId)?.name === "knowledge-researcher");
  const knowledgeContext = knowledgeTask
    ? parseKnowledgeContext(props.result)
    : null;
  const delivery = knowledgeTask ? parseKnowledgeDelivery(props.result) : null;
  const sourceStatus = knowledgeContext
    ? findKnowledgeSourceStatus(stream?.messages ?? [], props.toolCallId)
    : undefined;
  const part = summary
    ? {
        ...props,
        timing: {
          startedAt: Date.parse(summary.startedAt),
          ...(summary.terminalAt
            ? { completedAt: Date.parse(summary.terminalAt) }
            : {}),
        },
        isError: summary.terminal === "error" || props.isError,
      }
    : props;
  if (
    props.toolName !== "task" &&
    !agents.has(props.toolCallId) &&
    props.messages === undefined
  )
    return <ToolFallbackRouter {...props} />;
  return (
    <ToolCallFrame part={part}>
      <div
        className="space-y-3 rounded-xl border bg-muted/40 p-4 text-xs"
        data-slot="delegation-call"
        data-tool-call-id={props.toolCallId}
      >
        <p>
          {agents.get(props.toolCallId)?.name ??
            String(props.args?.subagent_type ?? props.toolName)}
        </p>
        <p className="whitespace-pre-wrap">
          {typeof props.args.description === "string"
            ? props.args.description
            : props.argsText}
        </p>
        {knowledgeTask ? (
          delivery ? (
            <KnowledgeDeliveryView delivery={delivery} />
          ) : knowledgeContext ? (
            <KnowledgeContextView
              context={knowledgeContext}
              sourceStatus={sourceStatus}
            />
          ) : (
            <p className="text-muted-foreground">
              {props.result === undefined && !part.isError
                ? "正在核对知识库证据…"
                : "本次研究未交付可核验证据。"}
            </p>
          )
        ) : (
          <ToolFallback.Result
            result={props.result}
            artifact={props.artifact}
          />
        )}
        {entry && <TaskOpenButton entry={entry} />}
      </div>
    </ToolCallFrame>
  );
}
export function TaskGroupContent({
  group,
  contentComponents,
}: {
  group: MessagePrimitive.GroupedParts.GroupPart;
  contentComponents?: PartComponents;
  externallyOwnedToolCallIds?: ReadonlySet<string>;
}) {
  const components = useMemo(
    () => ({
      ...contentComponents,
      ChainOfThought: undefined,
      tools: { ...contentComponents?.tools, Fallback: TaskToolUI },
    }),
    [contentComponents],
  );
  return (
    <div className="flex min-w-0 flex-col gap-2">
      {group.indices.map((index) => (
        <MessagePrimitive.PartByIndex
          key={index}
          index={index}
          components={components}
        />
      ))}
    </div>
  );
}
export function ScopedTaskMessages({
  selection,
  children,
}: {
  selection: TaskSelection;
  children: (input: {
    activityInput: {
      threadId: string;
      taskToolCallId: string;
      ui: readonly unknown[];
      isRunning: boolean;
      isLoading: boolean;
      pending: boolean;
      error: unknown;
    };
    phase: "loading" | "ready" | "unconfirmed";
    retryRead: () => void;
  }) => ReactNode;
}) {
  const stream = useLangChainStream();
  const rootMessages = useAuiState((s) => s.thread.messages);
  const rootUi = useLangChainState<readonly unknown[]>("ui", EMPTY_UI);
  const nativeMessages = useMemo(() => {
    let messages: readonly ThreadMessage[] = rootMessages;
    for (const id of [...selection.parentTaskIds, selection.toolCallId]) {
      const parts = messages
        .flatMap<ThreadMessage["content"][number]>((m) => [...m.content])
        .filter((p) => p.type === "tool-call" && p.toolCallId === id);
      if (parts.length !== 1 || parts[0]?.type !== "tool-call")
        return undefined;
      const nested = parts[0].messages;
      if (!nested) return undefined;
      messages = nested;
    }
    return messages;
  }, [rootMessages, selection.parentTaskIds, selection.toolCallId]);
  const index = useTaskIndex();
  const panel = useSidePanel();
  const [attempt, retry] = useState(0);
  const entry = index.entries.find(
    (e) => taskSelectionKey(e.selection) === taskSelectionKey(selection),
  );
  const current =
    selection.connectionKey === panel.owner.connectionKey &&
    selection.threadId === stream?.threadId;
  return stream && entry && current ? (
    <BoundTask
      key={taskSelectionKey(selection) + attempt}
      stream={stream}
      nativeMessages={nativeMessages}
      rootUi={rootUi}
      target={entry.snapshot}
      retryRead={() => retry((v) => v + 1)}
    >
      {children}
    </BoundTask>
  ) : index.phase === "loading" ? (
    <ThreadLoadSkeleton readOnly />
  ) : (
    <p role="status" className="p-4 text-sm text-muted-foreground">
      子智能体记录暂不可用
    </p>
  );
}
const EMPTY_UI: readonly unknown[] = [];
function BoundTask({
  stream,
  nativeMessages,
  rootUi,
  target,
  children,
  retryRead,
}: {
  stream: NonNullable<ReturnType<typeof useLangChainStream>>;
  target: Snapshot;
  nativeMessages?: readonly ThreadMessage[];
  rootUi: readonly unknown[];
  children: ComponentProps<typeof ScopedTaskMessages>["children"];
  retryRead: () => void;
}) {
  const messages = useMessages(stream, target);
  const index = useTaskIndex();
  const summary = index.entries.find(
    (entry) => entry.snapshot.id === target.id,
  )?.summary;
  const sessionRunId = summary?.logicalRunId;
  const [transcript, setTranscript] = useState<TaskSessionTranscript>();
  const running =
    !summary?.terminal && target.status === "running" && !!index.running;
  useEffect(() => {
    if (!sessionRunId) return;
    let current = true;
    let timer: ReturnType<typeof setTimeout>;
    let attempts = 0;
    async function read() {
      attempts++;
      let loaded = false;
      await stream.client.store
        .getItem(
          ["task-sessions", stream.threadId!],
          `transcript:${sessionRunId}:${target.id}`,
        )
        .then((item) => {
          if (
            current &&
            validTranscript(item?.value) &&
            item!.value.threadId === stream.threadId &&
            item!.value.toolCallId === target.id &&
            item!.value.logicalRunId === sessionRunId
          ) {
            setTranscript(item!.value);
            loaded = true;
          }
        })
        .catch(() => {
          /* The read state exposes a retry. */
        });
      if (current && (running || (!loaded && attempts < 15)))
        timer = setTimeout(read, 1000);
    }
    void read();
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [stream.client, stream.threadId, target.id, sessionRunId, running]);
  const persisted =
    transcript?.logicalRunId === sessionRunId &&
    transcript?.threadId === stream.threadId &&
    transcript?.toolCallId === target.id
      ? transcript
      : undefined;
  const visibleMessages =
    (persisted?.messages as LangChainBaseMessage[] | undefined) ?? messages;
  const [timedOut, setTimedOut] = useState(false);
  const ready = summary?.terminal
    ? !!persisted
    : (nativeMessages?.length ?? 0) > 0 || visibleMessages.length > 0;
  useEffect(() => {
    if (ready) return;
    const timer = setTimeout(() => setTimedOut(true), 15000);
    return () => clearTimeout(timer);
  }, [ready]);
  const converted = useExternalMessageConverter({
    messages: visibleMessages,
    callback: convertLangChainBaseMessage,
    isRunning: running,
  });
  const taskUserMessageId = transcript?.messages.findLast(
    (message) => message.type === "human",
  )?.id;
  const input = {
    threadId: stream.threadId!,
    taskToolCallId: target.id,
    // The shared view consumes the same official scoped messages and UI facts.
    ui: [
      ...rootUi,
      ...(summary?.transportRunId
        ? [
            {
              name: "run_activity",
              props: {
                schemaVersion: 1,
                recordKind: "run",
                threadId: summary.threadId,
                logicalRunId: summary.logicalRunId,
                transportRunId: summary.transportRunId,
                taskToolCallId: summary.toolCallId,
                ...(taskUserMessageId
                  ? { userMessageId: taskUserMessageId }
                  : {}),
                startedAt: summary.startedAt,
                ...(summary.terminal
                  ? {
                      terminal: summary.terminal,
                      terminalAt: summary.terminalAt,
                    }
                  : {}),
              },
            },
          ]
        : []),
      ...(nativeMessages ?? []).flatMap((m) =>
        m.content.flatMap((p) =>
          p.type === "data" && p.name === "run_activity"
            ? [{ name: "run_activity", props: p.data }]
            : [],
        ),
      ),
    ],
    isRunning: running,
    isLoading: !ready && !timedOut,
    pending: false,
    error: summary?.terminal === "error" ? "子智能体运行失败" : target.error,
  };
  return (
    <ReadonlyThreadProvider
      messages={
        nativeMessages?.length && (running || !persisted)
          ? nativeMessages
          : converted
      }
    >
      {children({
        activityInput: input,
        phase: ready ? "ready" : timedOut ? "unconfirmed" : "loading",
        retryRead,
      })}
    </ReadonlyThreadProvider>
  );
}
