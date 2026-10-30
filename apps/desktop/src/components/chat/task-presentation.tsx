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
import {
  assembledToBaseMessage,
  NAMESPACE_SEPARATOR,
} from "@langchain/langgraph-sdk/stream";
import { ThreadItemLoader } from "./thread-item-loader";
import { useChannel, useMessages } from "@langchain/react";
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
type Entry = { snapshot: Snapshot; selection: TaskSelection; ordinal: number };
type TaskIndex = {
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
  const index = projectTaskIndex(agents, stream, panel.owner);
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
  const { snapshot, ordinal } = entry;
  const parentRunning = !!useLangChainStream()?.isLoading;
  const panel = useSidePanel();
  const selected =
    panel.selection &&
    taskSelectionKey(panel.selection) === taskSelectionKey(entry.selection);
  const timing = {
    startedAt: snapshot.startedAt.getTime(),
    ...(snapshot.completedAt
      ? { completedAt: snapshot.completedAt.getTime() }
      : {}),
  };
  const elapsed = useTaskElapsed(
    timing,
    snapshot.status === "running" && parentRunning,
    true,
  );
  return (
    <li>
      <Button
        variant="ghost"
        aria-pressed={!!selected}
        className="h-auto w-full justify-start gap-2 py-2 text-left"
        onClick={onSelect}
      >
        {snapshot.status === "running" && parentRunning ? (
          <ThreadItemLoader aria-label="子智能体运行中" />
        ) : (
          <span
            aria-hidden="true"
            className={
              snapshot.status === "error" ? "text-destructive" : "text-primary"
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
            {snapshot.status === "complete"
              ? "已完成"
              : snapshot.status === "error"
                ? "运行失败"
                : parentRunning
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
  const parentRunning = !!useLangChainStream()?.isLoading;
  const running =
    parentRunning &&
    index.entries.some((entry) => entry.snapshot.status === "running");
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
  const index = useTaskIndex();
  const entry = index.entries.find(
    (item) => item.selection.toolCallId === props.toolCallId,
  );
  if (
    props.toolName !== "task" &&
    !agents.has(props.toolCallId) &&
    props.messages === undefined
  )
    return <ToolFallbackRouter {...props} />;
  return (
    <ToolCallFrame part={props}>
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
        <ToolFallback.Result result={props.result} artifact={props.artifact} />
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
  ) : (
    <p role="status" className="p-4 text-sm text-muted-foreground">
      {index.phase === "loading"
        ? "正在读取子智能体记录…"
        : "子智能体记录暂不可用"}
    </p>
  );
}
const EMPTY_UI: readonly unknown[] = [];
const VALUE_CHANNEL = ["values"] as const;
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
  const checkpointNamespace = target.namespace.join(NAMESPACE_SEPARATOR);
  const [history, setHistory] = useState<{
    namespace: string;
    messages: LangChainBaseMessage[];
    ui?: readonly unknown[];
  }>();
  useEffect(() => {
    // Raw channel subscriptions can start the pump before the SDK idle history
    // seed completes. A previous run's transcript needs its own checkpoint read.
    if (target.status === "running" && stream.isLoading) return;
    const controller = new AbortController();
    let current = true;
    void stream.client?.threads
      .getHistory(stream.threadId!, {
        limit: 1,
        checkpoint: { checkpoint_ns: checkpointNamespace },
        signal: controller.signal,
      })
      .then((states) => {
        const values = states[0]?.values as
          | { messages?: LangChainBaseMessage[]; ui?: readonly unknown[] }
          | undefined;
        if (
          current &&
          values &&
          Array.isArray(values.messages) &&
          values.messages.length
        ) {
          setHistory({
            namespace: checkpointNamespace,
            messages: values.messages,
            ui: values.ui,
          });
        }
      })
      .catch(() => {
        /* The read timeout exposes retry without losing live data. */
      });
    return () => {
      current = false;
      controller.abort();
    };
  }, [
    stream.client,
    stream.threadId,
    stream.isLoading,
    target.status,
    checkpointNamespace,
  ]);
  const historical =
    history?.namespace === checkpointNamespace ? history : undefined;
  // The locked SDK values/messages projections end at a model pause. The
  // public raw channel projection resumes and replays; retain a bounded buffer
  // and select only events at the exact official namespace, never descendants.
  const events = useChannel(stream, VALUE_CHANNEL, target, { bufferSize: 64 });
  const streamedState = useMemo(
    () =>
      events.findLast(
        (event) =>
          event.method === "values" &&
          event.params.namespace.length === target.namespace.length &&
          event.params.namespace.every(
            (part, index) => part === target.namespace[index],
          ),
      )?.params.data as
        | { messages?: LangChainBaseMessage[]; ui?: readonly unknown[] }
        | undefined,
    [events, target.namespace],
  );
  const state = historical ?? streamedState;
  const visibleMessages = useMemo(() => {
    if ((target.status === "running" && stream.isLoading) || !state?.messages)
      return messages;
    return state.messages.map((message) => {
      const record = message as LangChainBaseMessage & {
        type?: string;
        contentBlocks?: Parameters<typeof assembledToBaseMessage>[0]["blocks"];
      };
      return record.type === "ai" &&
        record.content == null &&
        record.contentBlocks
        ? assembledToBaseMessage({
            id: record.id,
            role: "ai",
            blocks: record.contentBlocks,
          })
        : message;
    });
  }, [messages, state, target.status, stream.isLoading]);
  const [timedOut, setTimedOut] = useState(false);
  const ready =
    (nativeMessages?.length ?? 0) > 0 ||
    state !== undefined ||
    messages.length > 0;
  useEffect(() => {
    if (ready) return;
    const timer = setTimeout(() => setTimedOut(true), 15000);
    return () => clearTimeout(timer);
  }, [ready]);
  const converted = useExternalMessageConverter({
    messages: visibleMessages,
    callback: convertLangChainBaseMessage,
    isRunning: target.status === "running" && stream.isLoading,
  });
  const input = {
    threadId: stream.threadId!,
    taskToolCallId: target.id,
    // The installed adapter already composes exact-namespace native transcripts.
    // SDK selectors currently include descendant values at depth 1; never let
    // those overwrite the native transcript or publish sibling activity.
    ui: [
      ...(state?.ui ?? []),
      ...rootUi,
      ...(nativeMessages ?? []).flatMap((m) =>
        m.content.flatMap((p) =>
          p.type === "data" && p.name === "run_activity"
            ? [{ name: "run_activity", props: p.data }]
            : [],
        ),
      ),
    ],
    isRunning: target.status === "running" && stream.isLoading,
    isLoading: !ready && !timedOut,
    pending: false,
    error: target.error,
  };
  return (
    <ReadonlyThreadProvider
      messages={
        nativeMessages?.length &&
        (target.status === "running" || !visibleMessages.length)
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
