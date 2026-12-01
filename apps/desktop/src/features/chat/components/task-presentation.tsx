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
  type ToolCallMessagePart,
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
  formatRunElapsed,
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
import { ArrowLeft, ArrowRight, Bot, ChevronDown, Eye } from "lucide-react";
import {
  ToolFallbackContent,
  ToolFallbackRoot,
  ToolFallbackTrigger,
} from "@/components/assistant-ui/elements/tool-fallback.aui";
import {
  createSubagentClient,
  subagentApprovalInterrupts,
} from "@/features/plugins/agent-client";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import type { components } from "@/features/plugins/generated/agent-contract";
import { ToolFallbackRouter } from "@/components/assistant-ui/elements/tool-ui/tool-fallback-router";
import {
  ToolGroupContent,
  ToolGroupRoot,
  ToolGroupTrigger,
} from "@/components/assistant-ui/elements/tool-group.aui";
import {
  findKnowledgeSourceStatus,
  KnowledgeContextView,
  KnowledgeDeliveryView,
  parseKnowledgeDelivery,
  parseKnowledgeContext,
} from "@/features/knowledge/components/knowledge-context";
import {
  type TaskSelection,
  taskSelectionKey,
  useSidePanel,
} from "./sidepanel/sidepanel-context";
import type { ReactNode } from "react";
import type { ActivityScopeInput } from "./run-activity-presentation";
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
  summary?: TaskSessionSummary;
  delegated?: components["schemas"]["SubagentView"];
};
type SubagentClient = ReturnType<typeof createSubagentClient>;
import type {
  TaskSessionSummary,
  TaskSessionTranscript,
} from "@/features/chat/generated/presentation-contract";
import {
  getSourceMessageIds,
  parseRunActivityRecord,
} from "@/features/chat/run-activity-contract";
import Ajv2020 from "ajv/dist/2020";
import presentationSchema from "@/features/chat/generated/presentation-contract.schema.json";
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
  client?: SubagentClient;
  refresh?: () => void;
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
            : "子智能体"),
        description:
          snapshot?.taskInput ??
          (typeof call.args?.description === "string"
            ? call.args.description
            : undefined),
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
  connection,
}: {
  children: ReactNode;
  connection?: AgentServerConnection;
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
  const client = useMemo(
    () => connection && createSubagentClient(connection),
    [connection],
  );
  const [delegated, setDelegated] = useState<{
    threadId: string;
    client: SubagentClient;
    tasks: readonly components["schemas"]["SubagentView"][];
    completionActivity: readonly components["schemas"]["TaskEvent"][];
  }>();
  const [asyncRevision, refreshAsync] = useState(0);
  const refresh = useMemo(() => () => refreshAsync((value) => value + 1), []);
  useEffect(() => {
    if (!client || !threadId || threadLoading) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const read = async () => {
      let again = parentRunning;
      try {
        const result = await client.list(threadId, controller.signal);
        if (controller.signal.aborted) return;
        setDelegated({
          threadId,
          client,
          tasks: result.tasks,
          completionActivity: result.completionActivity ?? [],
        });
        again ||= result.tasks.some((task) => isDelegatedActive(task.status));
      } catch {
        again = true;
      }
      if (again && !controller.signal.aborted) timer = setTimeout(read, 1100);
    };
    void read();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [
    client,
    threadId,
    threadLoading,
    parentRunning,
    messageCount,
    asyncRevision,
  ]);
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
    const tasks =
      delegated?.threadId === stream?.threadId && delegated?.client === client
        ? (delegated?.tasks ?? [])
        : [];
    const entries = tasks.map((task) => {
      const completions = delegated!.completionActivity.filter(
        (event) => event.sourceAgentPath === task.agentPath,
      );
      const known = new Set(task.events.map(({ eventId }) => eventId));
      const projectedTask = completions.length
        ? {
            ...task,
            events: [
              ...task.events,
              ...completions.filter(({ eventId }) => !known.has(eventId)),
            ],
          }
        : task;
      const parent = stream?.messages.find(
        (message) =>
          "tool_calls" in message &&
          Array.isArray(message.tool_calls) &&
          message.tool_calls.some((call) => call.id === task.toolCallId),
      );
      return {
        delegated: projectedTask,
        name: task.roleName,
        description: task.taskName,
        selection: {
          connectionKey: panel.owner.connectionKey,
          threadId: delegated!.threadId,
          ownerMessageId: parent?.id ?? task.id,
          parentTaskIds: [],
          toolCallId: task.toolCallId ?? task.id,
          taskId: task.id,
        },
      };
    });
    return {
      ...projected,
      phase: entries.length ? ("ready" as const) : projected.phase,
      entries: [...entries, ...projected.entries],
      running: parentRunning,
      client,
      refresh,
    };
  }, [
    agents,
    stream,
    panel.owner,
    stored,
    delegated,
    client,
    parentRunning,
    refresh,
  ]);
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

export function isDelegatedActive(
  status: components["schemas"]["SubagentView"]["status"],
) {
  return status === "starting" || status === "running";
}

export type DelegatedActivity = Pick<
  components["schemas"]["SubagentView"],
  "status" | "startedAt" | "finishedAt"
> &
  Partial<Pick<components["schemas"]["SubagentView"], "roleName">>;

export type DelegatedReport = Pick<
  components["schemas"]["TaskEvent"],
  "time" | "messageId"
>;

export function DelegatedReportNotice({ name }: { name?: string }) {
  return (
    <div
      data-slot="subagent-report"
      className="mt-2 text-xs text-muted-foreground"
    >
      <ul aria-label="子智能体回传">
        <TaskExchange action="reported" name={name} />
      </ul>
    </div>
  );
}

export function delegatedTaskTiming(task: DelegatedActivity) {
  const startedAt = Date.parse(task.startedAt);
  if (!Number.isFinite(startedAt)) return undefined;
  const completedAt = task.finishedAt ? Date.parse(task.finishedAt) : NaN;
  return Number.isFinite(completedAt) && completedAt >= startedAt
    ? { startedAt, completedAt }
    : { startedAt };
}

function delegatedStatus(
  status: components["schemas"]["SubagentView"]["status"],
) {
  return {
    starting: "运行中",
    running: "运行中",
    waiting: "等待审批",
    paused: "已暂停",
    completed: "",
    failed: "运行失败",
    cancelled: "已取消",
  }[status];
}

function RoleTitle({
  name,
  source,
  children,
}: {
  name: string;
  source?: string;
  children?: ReactNode;
}) {
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      <span className="truncate">{name}</span>
      {source && (
        <span className="shrink-0 rounded-full border px-1.5 text-[10px] text-muted-foreground">
          {source}
        </span>
      )}
      {children}
    </span>
  );
}

function TaskRow({ entry, onSelect }: { entry: Entry; onSelect: () => void }) {
  const { summary } = entry;
  const index = useTaskIndex();
  const panel = useSidePanel();
  const selected =
    panel.selection &&
    taskSelectionKey(panel.selection) === taskSelectionKey(entry.selection);
  const terminal = taskTerminal(entry);
  const running = entry.delegated
    ? isDelegatedActive(entry.delegated.status)
    : !terminal && !!index.running;
  const timing = entry.delegated
    ? delegatedTaskTiming(entry.delegated)
    : summary
      ? {
          startedAt: Date.parse(summary.startedAt),
          ...(summary.terminalAt
            ? { completedAt: Date.parse(summary.terminalAt) }
            : {}),
        }
      : undefined;
  const elapsed = useTaskElapsed(timing, running, true);
  const label = entry.delegated
    ? delegatedStatus(entry.delegated.status)
    : taskLabel(terminal, running);
  return (
    <li>
      <Button
        variant="ghost"
        aria-pressed={!!selected}
        className="h-auto w-full justify-start gap-2 py-2 text-left"
        onClick={onSelect}
      >
        <Bot
          aria-hidden="true"
          className="size-4 shrink-0 text-muted-foreground"
        />
        <span className="min-w-0 flex-1">
          <RoleTitle
            name={entry.name}
            source={
              entry.delegated
                ? (entry.delegated.sourceName ?? "内置")
                : undefined
            }
          />
          <span className="line-clamp-2 whitespace-normal text-xs text-muted-foreground">
            {entry.description}
          </span>
        </span>
        {(label || elapsed !== undefined) && (
          <span className="shrink-0 text-right text-xs">
            {label && <span className="block">{label}</span>}
            {elapsed !== undefined && (
              <span className="tabular-nums">
                {running ? "已处理" : "用时"} {formatRunElapsed(elapsed)}
              </span>
            )}
          </span>
        )}
      </Button>
    </li>
  );
}
export function SubagentSelector() {
  const index = useTaskIndex();
  const panel = useSidePanel();
  const [open, setOpen] = useState(false);
  const parentRunning = !!index.running;
  const running = index.entries.some((entry) =>
    entry.delegated
      ? isDelegatedActive(entry.delegated.status)
      : parentRunning && !taskTerminal(entry),
  );
  const currentTasks = index.entries.flatMap(({ delegated }) =>
    delegated ? [delegated] : [],
  );
  const counts = [
    [
      currentTasks.filter(({ status }) => isDelegatedActive(status)).length,
      "运行中",
    ],
    [
      currentTasks.filter(({ status }) => status === "waiting").length,
      "待审批",
    ],
    [currentTasks.filter(({ status }) => status === "paused").length, "已暂停"],
    [currentTasks.filter(({ status }) => status === "failed").length, "失败"],
    [
      currentTasks.filter(({ status }) => status === "cancelled").length,
      "已取消",
    ],
  ].flatMap(([count, label]) => (count ? [`${count} ${label}`] : []));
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
          <Bot aria-hidden="true" className="size-4" />
        )}
        {index.entries.length} 个子智能体
        <ChevronDown aria-hidden="true" className="size-3" />
      </PopoverTrigger>
      <PopoverContent align="end" className="w-96 max-w-[calc(100vw-2rem)] p-1">
        {counts.length > 0 && (
          <div className="flex items-center gap-2 border-b px-2 py-2 text-xs">
            <span className="flex-1 font-medium">子智能体</span>
            <span className="text-muted-foreground">{counts.join(" · ")}</span>
          </div>
        )}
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
  if (entry?.delegated) {
    if (entry.delegated.status === "completed") return "complete";
    if (entry.delegated.status === "cancelled") return "cancelled";
    if (entry.delegated.status === "failed") return "error";
    return undefined;
  }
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
  if (terminal === "complete") return "";
  return running ? "运行中" : "状态未确认";
}

function TaskOpenButton({ entry }: { entry: Entry }) {
  const panel = useSidePanel();
  return (
    <Button
      variant="ghost"
      size="xs"
      className="ml-auto shrink-0"
      aria-label={`查看 ${entry.name} 的子会话`}
      onClick={() => panel.selectTask(entry.selection)}
    >
      <Eye aria-hidden="true" className="size-4" />
    </Button>
  );
}

function taskEntryForCall(
  entries: readonly Entry[],
  callId: string,
  messageId: string,
  part?: ToolCallMessagePart,
) {
  return entries.find(({ selection }) => {
    if (selection.toolCallId !== callId) return false;
    const sourceIds = part ? getSourceMessageIds(part) : [];
    return sourceIds.length
      ? sourceIds.includes(selection.ownerMessageId)
      : selection.ownerMessageId === messageId;
  });
}

export function TaskToolUI(
  props: ComponentProps<ToolCallMessagePartComponent>,
) {
  const agents = useLangChainSubagents();
  const index = useTaskIndex();
  const ownerMessage = useAuiState((state) => state.message);
  const part = ownerMessage.content.find(
    (part): part is ToolCallMessagePart =>
      part.type === "tool-call" && part.toolCallId === props.toolCallId,
  );
  const entry = taskEntryForCall(
    index.entries,
    props.toolCallId,
    ownerMessage.id,
    part,
  );
  if (
    !isDelegationTool(props.toolName) &&
    entry?.delegated?.toolCallId !== props.toolCallId &&
    !agents.has(props.toolCallId) &&
    props.messages === undefined
  )
    return <ToolFallbackRouter {...props} />;

  const delivery = parseKnowledgeDelivery(props.result);
  const terminal = entry?.delegated
    ? taskTerminal(entry)
    : (entry?.summary?.terminal ??
      (props.isError || delivery?.outcome === "failed" ? "error" : undefined) ??
      (props.status.type === "incomplete" && props.status.reason === "cancelled"
        ? "cancelled"
        : !["start_knowledge_task", "spawn_agent"].includes(props.toolName) &&
            props.result !== undefined
          ? "complete"
          : taskTerminal(entry)));
  const running = entry?.delegated
    ? isDelegatedActive(entry.delegated.status)
    : !terminal &&
      props.result === undefined &&
      (props.status.type === "running" || !!index.running);
  const label = entry?.delegated
    ? delegatedStatus(entry.delegated.status)
    : props.status.type === "requires-action"
      ? "等待审批"
      : taskLabel(terminal, running);
  const role = props.args.role_id ?? props.args.subagent_type;
  const name =
    entry?.name ?? (typeof role === "string" && role ? role : "子智能体");
  return (
    <DelegatedTaskRow
      entry={entry}
      toolCallId={props.toolCallId}
      name={name}
      label={label}
      state={
        terminal ??
        (running ? "running" : (entry?.delegated?.status ?? "unconfirmed"))
      }
    />
  );
}

function isDelegationTool(name: string) {
  return (
    name === "task" || name === "start_knowledge_task" || name === "spawn_agent"
  );
}

export function isDelegationPart(
  part: ToolCallMessagePart,
  messageId: string,
  entries: readonly Entry[],
) {
  return (
    isDelegationTool(part.toolName) ||
    taskEntryForCall(entries, part.toolCallId, messageId, part)?.delegated
      ?.toolCallId === part.toolCallId
  );
}

const taskActions = {
  started: { label: "发送任务", direction: "right" },
  queued: { label: "补充消息", direction: "right" },
  updated: { label: "补充消息", direction: "right" },
  reviewing: { label: "检查结果" },
  waiting: { label: "请求审批", direction: "left" },
  paused: { label: "暂停任务", direction: "right" },
  continued: { label: "继续任务", direction: "right" },
  completed: { label: "准备结果" },
  reported: { label: "返回结果", direction: "left" },
  consumed: { label: "收件已读入" },
  failed: { label: "执行失败" },
  cancelled: { label: "取消任务", direction: "right" },
} as const;

function TaskExchange({
  action,
  name = "子智能体",
  source,
  target,
}: {
  action: keyof typeof taskActions;
  name?: string;
  source?: string | null;
  target?: string | null;
}) {
  const event = taskActions[action];
  const main = "主智能体";
  let direction = "direction" in event ? event.direction : undefined;
  if (source && target && action !== "completed") {
    if (source === "/root") direction = "right";
    else if (target === "/root") direction = "left";
    else direction = undefined;
  }
  const Arrow = direction === "left" ? ArrowLeft : ArrowRight;
  const accessibleLabel =
    direction === "left"
      ? `${name}向${main}${event.label}`
      : direction === "right"
        ? `${main}向${name}${event.label}`
        : `${name}${event.label}`;
  const endpoint = (agent: string) => (
    <span
      data-slot="handoff-agent"
      title={agent}
      className="inline-flex min-w-0 items-center gap-1.5"
    >
      <Bot aria-hidden="true" className="size-3.5 shrink-0" />
      <span className="min-w-0 wrap-anywhere">{agent}</span>
    </span>
  );
  return (
    <li
      aria-label={accessibleLabel}
      className="grid min-h-8 w-full max-w-sm grid-cols-[4.5rem_minmax(0,1fr)_minmax(0,1.5fr)] items-center gap-x-2 py-1 text-xs text-muted-foreground"
    >
      {direction && endpoint(main)}
      {direction && (
        <span
          data-slot="handoff-direction"
          className="col-start-2 flex flex-col items-center gap-1 text-center"
        >
          <span className="text-[11px] leading-4">{event.label}</span>
          <span aria-hidden="true" className="relative my-1 w-full border-t">
            <Arrow
              className={`absolute -top-[6.5px] size-3 ${direction === "left" ? "-left-0.5" : "-right-0.5"}`}
            />
          </span>
        </span>
      )}
      <span className="col-start-3 flex min-w-0 flex-col gap-0.5">
        {endpoint(name)}
        {!direction && (
          <span
            className={action === "failed" ? "text-destructive" : undefined}
          >
            {event.label}
          </span>
        )}
      </span>
    </li>
  );
}

function DelegatedTaskRow({
  entry,
  toolCallId,
  name,
  label,
  state,
}: {
  entry?: Entry;
  toolCallId: string;
  name: string;
  label: string;
  state: string;
}) {
  const events = entry?.delegated?.events;
  const latestExchange = events?.findLast(
    (event) =>
      event.action === "queued" ||
      event.action === "updated" ||
      event.action === "reviewing" ||
      event.action === "reported",
  )?.time;
  const [disclosure, setDisclosure] = useState<{
    exchange?: string;
    open: boolean;
  }>({ open: false });
  const open =
    disclosure.open ||
    !!(latestExchange && latestExchange !== disclosure.exchange);
  const source = entry?.delegated
    ? (entry.delegated.sourceName ?? "内置")
    : undefined;
  return (
    <div
      className="group/task-row flex min-w-0 items-start gap-1 rounded-md px-1"
      data-slot="delegation-call"
      data-tool-call-id={toolCallId}
      data-task-state={state}
    >
      <ToolFallbackRoot
        className="min-w-0 flex-1"
        open={open}
        onOpenChange={(open) =>
          setDisclosure({ exchange: latestExchange, open })
        }
      >
        <ToolFallbackTrigger
          toolName="task"
          title={name}
          aria-label={label ? `${name}，${label}` : name}
          titleSuffix={
            source ? (
              <span className="shrink-0 rounded-full border px-1.5 text-[10px] text-muted-foreground">
                {source}
              </span>
            ) : undefined
          }
          icon={Bot}
          stateLabel={label}
          liveRunning={state === "running"}
          isError={state === "error"}
          showDuration={false}
          disabled={!events?.length}
          className={`min-h-8 px-1 text-sm disabled:cursor-default ${!events?.length ? "[&_[data-slot=tool-fallback-trigger-chevron]]:hidden" : ""}`}
        />
        {!!events?.length && (
          <ToolFallbackContent>
            <ul
              aria-label="子智能体任务往来"
              className="ml-3 space-y-1 border-l py-1 pl-4"
            >
              {events.map((event, i) => (
                <TaskExchange
                  key={event.eventId ?? `${event.time}:${i}`}
                  action={event.action}
                  name={name}
                  source={event.sourceAgentPath}
                  target={event.targetAgentPath}
                />
              ))}
            </ul>
          </ToolFallbackContent>
        )}
      </ToolFallbackRoot>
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
  const { entries, running } = useTaskIndex();
  const message = useAuiState((state) => state.message);
  const components = useMemo(
    () => ({
      ...contentComponents,
      ChainOfThought: undefined,
      tools: { ...contentComponents?.tools, Fallback: TaskToolUI },
    }),
    [contentComponents],
  );
  const content = (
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
  const delegated = group.indices.flatMap((index) => {
    const part = message.content[index];
    if (part?.type !== "tool-call") return [];
    const task = taskEntryForCall(entries, part.toolCallId, message.id, part);
    return isDelegationTool(part.toolName) ||
      task?.delegated?.toolCallId === part.toolCallId
      ? [{ part, task }]
      : [];
  });
  if (!delegated.length) return content;
  const active = delegated.some(({ part, task }) =>
    task?.delegated
      ? isDelegatedActive(task.delegated.status)
      : !taskTerminal(task) && running && part.result === undefined,
  );
  const pending = delegated.some(
    ({ task }) => task?.delegated?.status === "waiting",
  );
  const errors = delegated.filter(
    ({ part, task }) => part.isError || taskTerminal(task) === "error",
  ).length;
  return (
    <ToolGroupRoot variant="ghost" defaultOpen>
      <ToolGroupTrigger
        icon={Bot}
        count={delegated.length}
        label={`子智能体 · ${delegated.length} 个任务`}
        active={active}
        showActivitySpinner
        stateLabel={
          pending
            ? "待审批"
            : errors
              ? `${errors} 项失败`
              : active
                ? "运行中"
                : undefined
        }
        stateError={errors > 0}
      />
      <ToolGroupContent>{content}</ToolGroupContent>
    </ToolGroupRoot>
  );
}
export function ScopedTaskMessages({
  selection,
  children,
}: {
  selection: TaskSelection;
  children: (input: {
    activityInput: ActivityScopeInput;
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
  if (entry?.delegated && index.client && current)
    return (
      <DelegatedTaskTranscript
        key={entry.delegated.id}
        entry={entry}
        client={index.client}
        parent={selection.threadId}
      >
        {children}
      </DelegatedTaskTranscript>
    );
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

function DelegatedTaskTranscript({
  entry,
  client,
  parent,
  children,
}: {
  entry: Entry;
  client: SubagentClient;
  parent: string;
  children: ComponentProps<typeof ScopedTaskMessages>["children"];
}) {
  const task = entry.delegated!;
  const { id, status, runId, logicalTurnId } = task;
  const [detail, setDetail] =
    useState<components["schemas"]["SubagentDetail"]>();
  const [failed, setFailed] = useState(false);
  const [revision, setRevision] = useState(0);
  const currentDetail =
    detail?.task.runId === runId &&
    detail?.task.id === id &&
    (detail?.task.logicalTurnId ?? null) === (logicalTurnId ?? null)
      ? detail
      : undefined;
  const currentTask = currentDetail?.task ?? task;
  const latestEvents =
    task.events.length >= currentTask.events.length
      ? task.events
      : currentTask.events;
  const reports = useMemo(
    () =>
      logicalTurnId
        ? []
        : latestEvents.filter((event) => event.action === "reported"),
    [latestEvents, logicalTurnId],
  );
  const detailStatus = currentTask.status;
  const running = isDelegatedActive(detailStatus);
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function read() {
      try {
        const next = await client.detail(parent, id, controller.signal);
        if (controller.signal.aborted) return;
        if (
          next.task.id === id &&
          next.task.runId === runId &&
          (next.task.logicalTurnId ?? null) === (logicalTurnId ?? null)
        ) {
          setDetail(next);
          setFailed(false);
        }
      } catch {
        if (!controller.signal.aborted) setFailed(true);
      }
      if (running && !controller.signal.aborted) timer = setTimeout(read, 1000);
    }
    void read();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [client, id, logicalTurnId, parent, revision, running, runId, status]);
  const presentation = useMemo(
    () =>
      logicalTurnId && currentDetail
        ? {
            messages: (currentDetail.messages ?? []) as DelegatedMessage[],
            ui: currentDetail.ui ?? [],
          }
        : delegatedTranscriptPresentation(
            currentTask,
            latestEvents,
            (currentDetail?.messages ?? []) as DelegatedMessage[],
          ),
    [currentTask, currentDetail, latestEvents, logicalTurnId],
  );
  const converted = useExternalMessageConverter({
    messages: presentation.messages as LangChainBaseMessage[],
    callback: convertLangChainBaseMessage,
    isRunning: running,
  });
  const interrupts = currentDetail && subagentApprovalInterrupts(currentDetail);
  const delivery =
    currentDetail && parseKnowledgeDelivery(currentDetail.knowledgeDelivery);
  return (
    <ReadonlyThreadProvider messages={converted}>
      {children({
        activityInput: {
          threadId: id,
          taskToolCallId: null,
          ui: presentation.ui,
          isRunning: running,
          isLoading: false,
          pending: !!interrupts?.length,
          interrupts,
          error: detailStatus === "failed" ? "子智能体运行失败" : undefined,
          delegatedTask: currentTask,
          delegatedReports: reports,
        },
        phase: currentDetail ? "ready" : failed ? "unconfirmed" : "loading",
        retryRead: () => setRevision((value) => value + 1),
        evidence: delivery ? (
          <KnowledgeDeliveryView delivery={delivery} />
        ) : undefined,
      })}
    </ReadonlyThreadProvider>
  );
}

type DelegatedMessage = Omit<LangChainBaseMessage, "_getType"> & {
  type?: string;
  _getType?: LangChainBaseMessage["_getType"];
};

function delegatedMessageType(message: DelegatedMessage) {
  return message._getType?.() ?? message.type;
}

export function delegatedTranscriptPresentation(
  task: components["schemas"]["SubagentView"],
  events: readonly components["schemas"]["TaskEvent"][],
  transcript: DelegatedMessage[],
) {
  // Delivery review is a child-side process step within the current invocation.
  const reviews = new Set<string>();
  const messages = transcript.map((message) => {
    if (
      delegatedMessageType(message) !== "human" ||
      !message.id ||
      !(
        message.additional_kwargs?.delivery_review ||
        (typeof message.content === "string" &&
          message.content.startsWith("在同一次调查中修正整份交付"))
      )
    )
      return message;
    reviews.add(message.id);
    return {
      ...message,
      _getType: undefined,
      type: "ai",
      content: "正在复核交付缺项",
    };
  });
  const userIndex = new Map(
    messages.flatMap((message, index) =>
      delegatedMessageType(message) === "human" && message.id
        ? [[message.id, index] as const]
        : [],
    ),
  );
  const starts = events.flatMap((event, eventIndex) => {
    if (event.action !== "started" && event.action !== "updated") return [];
    const index = event.messageId ? userIndex.get(event.messageId) : undefined;
    return index !== undefined && event.runId && event.time
      ? [{ eventIndex, index, runId: event.runId, time: event.time }]
      : [];
  });
  if (!starts.length && task.runId && userIndex.size) {
    const index = [...userIndex.values()].at(-1)!;
    starts.push({
      eventIndex: Math.max(
        0,
        events.findLastIndex(
          (event) => event.action === "started" || event.action === "updated",
        ),
      ),
      index,
      runId: task.runId,
      time: task.startedAt,
    });
  }
  const ui = starts.flatMap((start, position) => {
    const next = starts[position + 1];
    const part = messages.slice(start.index + 1, next?.index);
    const terminalEvent = events
      .slice(start.eventIndex, next?.eventIndex)
      .findLast(
        (event) =>
          event.action === "completed" ||
          event.action === "failed" ||
          event.action === "cancelled",
      );
    const terminal =
      terminalEvent?.action === "completed"
        ? "complete"
        : terminalEvent?.action === "failed"
          ? "error"
          : terminalEvent
            ? "cancelled"
            : undefined;
    const terminalAt = terminalEvent?.time;
    const identity = {
      schemaVersion: 1,
      threadId: task.id,
      logicalRunId: start.runId,
      transportRunId: start.runId,
    };
    const final = part.findLast(
      (message) =>
        delegatedMessageType(message) === "ai" &&
        !!message.id &&
        !reviews.has(message.id) &&
        !message.tool_calls?.length,
    );
    const reported = events
      .slice(start.eventIndex, next?.eventIndex)
      .find((event) => event.action === "reported")?.messageId;
    const answer =
      reported || (terminal === "complete" ? final?.id : undefined);
    return [
      {
        name: "run_activity",
        props: {
          ...identity,
          recordKind: "run",
          userMessageId: messages[start.index]?.id,
          startedAt: start.time,
          ...(terminalAt ? { terminal, terminalAt } : {}),
        },
      },
      ...part.flatMap((message) => {
        if (
          delegatedMessageType(message) !== "ai" ||
          !message.id ||
          (!terminal && message === final && message === part.at(-1))
        )
          return [];
        return [
          {
            name: "run_activity",
            props: {
              ...identity,
              recordKind: "source",
              sourceMessageId: message.id,
              classification: message.id === answer ? "answer" : "commentary",
            },
          },
        ];
      }),
    ];
  });
  return { messages, ui };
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
  const nativeActivity = (nativeMessages ?? []).flatMap((message) =>
    message.content.flatMap((part) =>
      part.type === "data" && part.name === "run_activity"
        ? [{ name: "run_activity", props: part.data }]
        : [],
    ),
  );
  const capturedActivity = [...rootUi, ...nativeActivity];
  // The restored timing record must keep the branch of its tool and answer records.
  const recordedBranch = capturedActivity
    .flatMap((item) => {
      const widget = item as {
        name?: string;
        props?: { taskToolCallId?: string };
      } | null;
      const record =
        widget?.name === "run_activity" &&
        widget.props?.taskToolCallId === callId
          ? parseRunActivityRecord(widget.props)
          : null;
      return record?.recordKind === "run" &&
        record.threadId === summary?.threadId &&
        record.logicalRunId === summary?.logicalRunId &&
        record.branchCheckpointId
        ? [record.branchCheckpointId]
        : [];
    })
    .at(-1);
  const displayedMessages =
    nativeMessages?.length && !persisted?.messages.length
      ? nativeMessages
      : converted;
  const input = {
    threadId: stream.threadId!,
    taskToolCallId: callId,
    // The shared view consumes the same official scoped messages and UI facts.
    ui: [
      ...capturedActivity,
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
                ...(recordedBranch
                  ? { branchCheckpointId: recordedBranch }
                  : {}),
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
    <ReadonlyThreadProvider messages={displayedMessages}>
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
