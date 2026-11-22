"use client";
import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useRef,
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
  useLangChainError,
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
import { ToolFallbackRouter } from "@/components/assistant-ui/elements/tool-ui/tool-fallback-router";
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
  snapshot?: Snapshot;
  name: string;
  description?: string;
  result?: LangChainBaseMessage;
  selection: TaskSelection;
  ordinal: number;
  summary?: TaskSessionSummary;
};
import type {
  TaskSessionSummary,
  TaskSessionTranscript,
} from "@/lib/agent-server/generated/presentation-contract";
import { getSourceMessageIds } from "@/lib/agent-server/run-activity-contract";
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
  incomplete?: boolean;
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
  records: readonly TaskSessionSummary[],
): TaskIndex {
  if (
    !stream ||
    stream.isThreadLoading ||
    stream.threadId !== (owner.remoteId ?? owner.threadId)
  )
    return { phase: "loading", entries: [] };
  const results = new Map(
    stream.messages.flatMap((message) =>
      message.type === "tool" &&
      "tool_call_id" in message &&
      typeof message.tool_call_id === "string"
        ? [[message.tool_call_id, message as LangChainBaseMessage] as const]
        : [],
    ),
  );
  const entries: Entry[] = [];
  const seen = new Set<string>();
  let incomplete = false;
  for (const message of stream.messages) {
    const calls = "tool_calls" in message ? message.tool_calls : undefined;
    if (!Array.isArray(calls)) continue;
    for (const call of calls) {
      const snapshot = agents.get(call.id);
      if (!snapshot && call.name !== "task") continue;
      if (!message.id || seen.has(call.id))
        return { phase: "unavailable", entries: [] };
      seen.add(call.id);
      const summary = records.find(
        (record) =>
          record.toolCallId === call.id && record.ownerMessageId === message.id,
      );
      const result = results.get(call.id);
      if (!snapshot && !summary && !result) {
        incomplete = true;
        continue;
      }
      entries.push({
        snapshot,
        summary,
        result,
        name:
          snapshot?.name ??
          (typeof call.args?.subagent_type === "string"
            ? call.args.subagent_type
            : "task"),
        description:
          snapshot?.taskInput ??
          (typeof call.args?.description === "string"
            ? call.args.description
            : undefined),
        ordinal: entries.length + 1,
        selection: {
          connectionKey: owner.connectionKey,
          threadId: stream.threadId!,
          ownerMessageId: message.id,
          parentTaskIds: [],
          toolCallId: call.id,
        },
      });
    }
  }
  for (const snapshot of agents.values()) {
    if (!snapshot.parentId || seen.has(snapshot.id)) continue;
    const parent = entries.find(
      (entry) => entry.selection.toolCallId === snapshot.parentId,
    );
    if (!parent) continue;
    entries.push({
      snapshot,
      name: snapshot.name,
      description: snapshot.taskInput,
      ordinal: entries.length + 1,
      selection: {
        ...parent.selection,
        parentTaskIds: [
          ...parent.selection.parentTaskIds,
          parent.selection.toolCallId,
        ],
        toolCallId: snapshot.id,
      },
    });
  }
  return {
    phase:
      incomplete && !entries.length
        ? stream.isLoading
          ? "loading"
          : "unavailable"
        : "ready",
    entries,
    incomplete,
  };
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
  const expectedCallsKey = JSON.stringify(
    stream?.messages.flatMap((message) =>
      "tool_calls" in message && Array.isArray(message.tool_calls)
        ? message.tool_calls
            .filter((call) => call.name === "task")
            .map((call) => call.id)
        : [],
    ) ?? [],
  );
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
    const records =
      stored?.threadId === stream?.threadId &&
      stored?.connectionKey === panel.owner.connectionKey
        ? [...stored.records].sort(
            (a, b) => Date.parse(b.startedAt) - Date.parse(a.startedAt),
          )
        : [];
    const projected = projectTaskIndex(agents, stream, panel.owner, records);
    return { ...projected, running: parentRunning };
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
  const { ordinal, summary } = entry;
  const index = useTaskIndex();
  const panel = useSidePanel();
  const selected =
    panel.selection &&
    taskSelectionKey(panel.selection) === taskSelectionKey(entry.selection);
  const terminal = taskTerminal(entry);
  const running = !terminal && !!index.running;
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
              terminal === "error" ? "text-destructive" : "text-primary"
            }
          >
            ●
          </span>
        )}
        <span className="min-w-0 flex-1">
          <span className="block truncate">
            {entry.name} · 调用 {ordinal}
          </span>
          <span className="line-clamp-2 whitespace-normal text-xs text-muted-foreground">
            {entry.description}
          </span>
        </span>
        <span className="shrink-0 text-right text-xs">
          <span className="block">{taskLabel(terminal, running)}</span>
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
    parentRunning && index.entries.some((entry) => !taskTerminal(entry));
  if (
    index.phase === "loading" ||
    (index.phase === "ready" && !index.entries.length)
  )
    return null;
  if (index.phase === "unavailable" || (!parentRunning && index.incomplete))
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
type Terminal = NonNullable<TaskSessionSummary["terminal"]>;

function taskTerminal(entry: Entry | undefined): Terminal | undefined {
  if (entry?.summary?.terminal) return entry.summary.terminal;
  const result = entry?.result?.content ?? entry?.snapshot?.output;
  if (
    parseKnowledgeDelivery(result)?.outcome === "failed" ||
    (entry?.result &&
      "status" in entry.result &&
      entry.result.status === "error") ||
    entry?.snapshot?.status === "error"
  )
    return "error";
  if (entry?.result || entry?.snapshot?.status === "complete")
    return "complete";
}

function taskLabel(terminal: Terminal | undefined, running: boolean) {
  if (terminal === "cancelled") return "已取消";
  if (terminal === "error") return "运行失败";
  if (terminal === "complete") return "已完成";
  return running ? "运行中" : "状态未确认";
}

function TaskOpenButton({ entry }: { entry: Entry }) {
  const panel = useSidePanel();
  return (
    <Button
      variant="ghost"
      size="xs"
      className="ml-auto shrink-0"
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
  const index = useTaskIndex();
  const ownerMessage = useAuiState((state) => state.message);
  const part = ownerMessage.content.find(
    (part) => part.type === "tool-call" && part.toolCallId === props.toolCallId,
  );
  const ownerIds = part ? getSourceMessageIds(part) : [];
  const entry = index.entries.find(
    (item) =>
      item.selection.toolCallId === props.toolCallId &&
      (item.selection.ownerMessageId === ownerMessage.id ||
        ownerIds.includes(item.selection.ownerMessageId)),
  );
  if (
    props.toolName !== "task" &&
    !agents.has(props.toolCallId) &&
    props.messages === undefined
  )
    return <ToolFallbackRouter {...props} />;

  const delivery = parseKnowledgeDelivery(props.result);
  const terminal =
    entry?.summary?.terminal ??
    (props.isError || delivery?.outcome === "failed" ? "error" : undefined) ??
    (props.result !== undefined ? "complete" : taskTerminal(entry));
  const running =
    !terminal && (props.status.type === "running" || !!index.running);
  const name =
    entry?.name ??
    (typeof props.args.subagent_type === "string"
      ? props.args.subagent_type
      : "task");
  return (
    <div
      className="flex min-w-0 items-center gap-2 rounded-md border px-2 py-1 text-xs text-muted-foreground"
      data-slot="delegation-call"
      data-tool-call-id={props.toolCallId}
      data-task-state={terminal ?? (running ? "running" : "unconfirmed")}
    >
      {running && <ThreadItemLoader aria-label="子智能体运行中" />}
      <span role="status" className="min-w-0 truncate">
        调用子智能体 · {name} · {taskLabel(terminal, running)}
      </span>
      {entry && <TaskOpenButton entry={entry} />}
    </div>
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
    evidence?: ReactNode;
    reconnecting?: boolean;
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
  const TranscriptReader = entry?.snapshot ? LiveTask : BoundTask;
  return stream && entry && current ? (
    <TranscriptReader
      key={taskSelectionKey(selection) + attempt}
      stream={stream}
      nativeMessages={nativeMessages}
      rootUi={rootUi}
      entry={entry}
      retryRead={() => retry((v) => v + 1)}
    >
      {children}
    </TranscriptReader>
  ) : index.phase === "loading" ? (
    <ThreadLoadSkeleton readOnly />
  ) : (
    <p role="status" className="p-4 text-sm text-muted-foreground">
      子智能体记录暂不可用
    </p>
  );
}
const EMPTY_UI: readonly unknown[] = [];
type BoundTaskProps = {
  stream: NonNullable<ReturnType<typeof useLangChainStream>>;
  entry: Entry;
  liveMessages?: readonly LangChainBaseMessage[];
  nativeMessages?: readonly ThreadMessage[];
  rootUi: readonly unknown[];
  children: ComponentProps<typeof ScopedTaskMessages>["children"];
  retryRead: () => void;
};

function LiveTask(props: BoundTaskProps) {
  const messages = useMessages(props.stream, props.entry.snapshot!);
  return <BoundTask {...props} liveMessages={messages} />;
}

function BoundTask({
  stream,
  entry,
  liveMessages,
  nativeMessages,
  rootUi,
  children,
  retryRead,
}: BoundTaskProps) {
  const index = useTaskIndex();
  const summary = entry.summary;
  const callId = entry.selection.toolCallId;
  const streamError = useLangChainError();
  const observedTerminal = taskTerminal(entry);
  const [restored, setRestored] = useState<{
    result?: LangChainBaseMessage;
    terminal?: Terminal;
  }>();
  const [reconnectingRun, setReconnectingRun] = useState<string>();
  const cursor = useRef<{ runId: string; eventId: string } | undefined>(
    undefined,
  );
  const threadId = stream.threadId;
  const runId = summary?.transportRunId;
  const recover = !!(
    threadId &&
    runId &&
    !observedTerminal &&
    (streamError || !index.running)
  );
  const reconnecting = recover && reconnectingRun === runId;
  useEffect(() => {
    if (!recover || !threadId || !runId || !stream.client.runs) return;
    const controller = new AbortController();
    const { signal } = controller;
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function restore() {
      const state = await stream.client.threads.getState(threadId!, undefined, {
        signal,
      });
      const messages = (
        state.values as { messages?: LangChainBaseMessage[] } | undefined
      )?.messages;
      const owner = messages?.find(
        (message) =>
          message.id === entry.selection.ownerMessageId &&
          message.tool_calls?.some(
            (call) => call.id === callId && call.name === "task",
          ),
      );
      const result = owner
        ? messages?.findLast((message) => message.tool_call_id === callId)
        : undefined;
      if (!signal.aborted && result) {
        setReconnectingRun(undefined);
        setRestored({
          result,
          terminal:
            result.status === "error" ||
            parseKnowledgeDelivery(result.content)?.outcome === "failed"
              ? "error"
              : "complete",
        });
      }
      return result;
    }
    async function follow() {
      try {
        const run = await stream.client.runs.get(threadId!, runId!, { signal });
        if (signal.aborted) return;
        if (run.status === "pending" || run.status === "running") {
          setReconnectingRun(runId);
          for await (const event of stream.client.runs.joinStream(
            threadId!,
            runId!,
            {
              signal,
              cancelOnDisconnect: false,
              streamMode: ["values", "updates", "messages"],
              lastEventId:
                cursor.current?.runId === runId
                  ? cursor.current?.eventId
                  : undefined,
            },
          )) {
            if (event.id) cursor.current = { runId: runId!, eventId: event.id };
          }
          if (!(await restore()) && !signal.aborted)
            timer = setTimeout(follow, 1000);
        } else {
          const result = await restore();
          if (!signal.aborted) {
            setReconnectingRun(undefined);
            if (!result && ["error", "timeout"].includes(run.status))
              setRestored({ terminal: "error" });
          }
        }
      } catch (error) {
        if (signal.aborted) return;
        if (
          error &&
          typeof error === "object" &&
          "status" in error &&
          [404, 410].includes(Number(error.status))
        )
          cursor.current = undefined;
        if (!(await restore().catch(() => undefined)) && !signal.aborted)
          timer = setTimeout(follow, 1000);
      }
    }
    void follow();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [
    stream.client,
    threadId,
    runId,
    callId,
    entry.selection.ownerMessageId,
    recover,
  ]);
  const terminal = observedTerminal ?? restored?.terminal;
  const sessionRunId = summary?.logicalRunId;
  const [transcript, setTranscript] = useState<TaskSessionTranscript>();
  const running = !terminal && (!!index.running || reconnecting);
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
          `transcript:${sessionRunId}:${callId}`,
        )
        .then((item) => {
          if (
            current &&
            validTranscript(item?.value) &&
            item!.value.threadId === stream.threadId &&
            item!.value.toolCallId === callId &&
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
  }, [stream.client, stream.threadId, callId, sessionRunId, running]);
  const persisted =
    transcript?.logicalRunId === sessionRunId &&
    transcript?.threadId === stream.threadId &&
    transcript?.toolCallId === callId
      ? transcript
      : undefined;
  const visibleMessages = useMemo(() => {
    const captured = persisted?.messages as LangChainBaseMessage[] | undefined;
    if (!captured?.length) return liveMessages ?? [];
    if (!running || !liveMessages?.length) return captured;
    const capturedIds = new Set(captured.map((message) => message.id));
    // Scoped streams can expose only the active message, especially on join.
    return [
      ...captured,
      ...liveMessages.filter(
        (message) => !message.id || !capturedIds.has(message.id),
      ),
    ];
  }, [persisted, liveMessages, running]);
  const [timedOut, setTimedOut] = useState(false);
  const ready =
    terminal && summary
      ? !!persisted
      : (nativeMessages?.length ?? 0) > 0 || visibleMessages.length > 0;
  useEffect(() => {
    if (ready) return;
    const timer = setTimeout(() => setTimedOut(true), 15000);
    return () => clearTimeout(timer);
  }, [ready]);
  const converted = useExternalMessageConverter({
    messages: [...visibleMessages],
    callback: convertLangChainBaseMessage,
    isRunning: running,
  });
  const taskUserMessageId = transcript?.messages.findLast(
    (message) => message.type === "human",
  )?.id;
  const input = {
    threadId: stream.threadId!,
    taskToolCallId: callId,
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
    error: terminal === "error" ? "子智能体运行失败" : entry.snapshot?.error,
  };
  const result =
    entry.result?.content ??
    restored?.result?.content ??
    entry.snapshot?.output;
  const delivery = parseKnowledgeDelivery(result);
  const historical = delivery ? null : parseKnowledgeContext(result);
  const evidence = delivery ? (
    <KnowledgeDeliveryView delivery={delivery} />
  ) : historical ? (
    <KnowledgeContextView
      context={historical}
      sourceStatus={findKnowledgeSourceStatus(stream.messages, callId)}
    />
  ) : undefined;
  return (
    <ReadonlyThreadProvider
      messages={
        nativeMessages?.length && !persisted?.messages.length
          ? nativeMessages
          : converted
      }
    >
      {children({
        activityInput: input,
        phase: ready ? "ready" : timedOut ? "unconfirmed" : "loading",
        retryRead,
        evidence,
        reconnecting: reconnecting && !terminal,
      })}
    </ReadonlyThreadProvider>
  );
}
