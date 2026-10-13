"use client";

import { createContext, useContext, useMemo, type ComponentProps } from "react";
import {
  MessagePartPrimitive,
  MessagePrimitive,
  ReadonlyThreadProvider,
  ThreadPrimitive,
  useExternalMessageConverter,
  useAuiState,
  type ToolCallMessagePartComponent,
  type SourceMessagePartComponent,
} from "@assistant-ui/react";
import {
  convertLangChainBaseMessage,
  useLangChainStream,
  useLangChainSubagents,
  type LangChainBaseMessage,
  type SubagentDiscoverySnapshot,
} from "@assistant-ui/react-langchain";
import { useMessages, useValues, type AnyStream } from "@langchain/react";
import { isMcpAppUri } from "@assistant-ui/core";
import { TaskCard } from "@/components/assistant-ui/elements/task-card";
import {
  taskLabel,
  taskMeta,
  taskStateOf,
  useTaskElapsed,
  formatElapsed,
} from "@/components/assistant-ui/utils/task";
import { MarkdownText } from "@/components/assistant-ui/elements/markdown-text";
import { Reasoning } from "@/components/assistant-ui/elements/reasoning.aui";
import { File } from "@/components/assistant-ui/elements/file";
import { Image } from "@/components/assistant-ui/elements/image";
import {
  ToolFallback,
  ToolFallbackApproval,
  ToolFallbackError,
  formatUnknownValue,
  offersInterruptAction,
} from "@/components/assistant-ui/elements/tool-fallback.aui";

export type PartComponents = NonNullable<
  ComponentProps<typeof MessagePrimitive.Parts>["components"]
>;
const ContentComponents = createContext<PartComponents | undefined>(undefined);
type TaskView = {
  stream: AnyStream;
  subagents: ReadonlyMap<string, SubagentDiscoverySnapshot>;
  stateMessages?: readonly LangChainBaseMessage[];
};
const NativeTaskView = createContext<TaskView | undefined>(undefined);
function useTaskView() {
  const inherited = useContext(NativeTaskView);
  const stream = useLangChainStream();
  const subagents = useLangChainSubagents();
  return useMemo(
    () => inherited ?? (stream ? { stream, subagents } : undefined),
    [inherited, stream, subagents],
  );
}
const EMPTY_ACTION_POLICY = {
  historyReadOnly: false,
  ownedToolCallIds: new Set<string>() as ReadonlySet<string>,
};
const ActionPolicy = createContext(EMPTY_ACTION_POLICY);
const Source: SourceMessagePartComponent = ({ title, url }) => (
  <a href={url && /^https?:\/\//i.test(url) ? url : undefined} rel="noreferrer">
    {title ?? url}
  </a>
);

// Registry TaskGroup has no content/action slots. This public composition keeps
// reasoning, optional content renderers and the existing sole approval owner.
function TaskMessage() {
  const content = useContext(ContentComponents);
  const components = useMemo(
    () => ({
      Text: MarkdownText,
      Reasoning,
      Source,
      File,
      Image,
      ...content,
      ChainOfThought: undefined,
      tools: { ...content?.tools, Fallback: TaskTool },
    }),
    [content],
  );
  return (
    <MessagePrimitive.Root className="flex min-w-0 flex-col gap-1 text-xs leading-relaxed">
      <MessagePrimitive.Parts components={components} />
    </MessagePrimitive.Root>
  );
}
function TaskTool(props: ComponentProps<ToolCallMessagePartComponent>) {
  const content = useContext(ContentComponents);
  const policy = useContext(ActionPolicy);
  const view = useTaskView();
  // Streaming ToolMessage envelopes omit status. The canonical child state
  // carries the actual outcome; correlate by the native tool-call id.
  const result = view?.stateMessages?.findLast(
    (message) =>
      message._getType() === "tool" &&
      message.tool_call_id === props.toolCallId,
  );
  const isError = result ? result.status === "error" : props.isError;
  if (
    (props.messages !== undefined || view?.subagents.has(props.toolCallId)) &&
    !isMcpAppUri(props.mcp?.app?.resourceUri)
  )
    return (
      <TaskCardContent
        {...props}
        isError={isError}
        contentComponents={content}
        hideActions={
          policy.historyReadOnly ||
          policy.ownedToolCallIds.has(props.toolCallId)
        }
      />
    );
  const tools = content?.tools;
  const Fallback =
    tools && "Override" in tools
      ? tools.Override
      : (tools?.Fallback ?? ToolFallback);
  return (
    <div
      className="contents"
      data-tool-call-id={props.toolCallId}
      data-tool-error={isError}
    >
      <Fallback {...props} isError={isError} />
    </div>
  );
}

function ScopedTaskMessages({
  view,
  target,
}: {
  view: TaskView;
  target: SubagentDiscoverySnapshot;
}) {
  const messages = useMessages(view.stream, target);
  const state = useValues<{ messages?: LangChainBaseMessage[] }>(
    view.stream,
    target,
  );
  const scope = useMemo(
    () => ({ ...view, stateMessages: state?.messages }),
    [view, state?.messages],
  );
  const converted = useExternalMessageConverter({
    messages,
    callback: convertLangChainBaseMessage,
    isRunning: target.status === "running",
  });
  return (
    <NativeTaskView.Provider value={scope}>
      <ReadonlyThreadProvider messages={converted}>
        <ThreadPrimitive.Messages>
          {() => <TaskMessage />}
        </ThreadPrimitive.Messages>
      </ReadonlyThreadProvider>
    </NativeTaskView.Provider>
  );
}

function TaskTranscript({
  view,
  toolCallId,
}: {
  view: TaskView | undefined;
  toolCallId: string;
}) {
  const target = view?.subagents.get(toolCallId);
  return view && target ? (
    <ScopedTaskMessages view={view} target={target} />
  ) : (
    <MessagePartPrimitive.Messages components={{ Message: TaskMessage }} />
  );
}
export function TaskCardContent({
  contentComponents,
  hideActions = false,
  ...part
}: ComponentProps<ToolCallMessagePartComponent> & {
  contentComponents?: PartComponents;
  hideActions?: boolean;
}) {
  const view = useTaskView();
  const elapsed = useTaskElapsed(
    part.timing,
    part.status.type === "running" || part.status.type === "requires-action",
  );
  const canAnswer = useAuiState(
    (state) => state.thread.capabilities.answerToolCall,
  );
  const showError =
    part.status.type === "incomplete" && part.status.error != null;
  const pending =
    part.approval == null ||
    (part.approval.approved === undefined &&
      part.approval.resolution === undefined);
  const actions =
    part.status.type === "requires-action" &&
    pending &&
    offersInterruptAction(part.status, part.approval, part.interrupt) &&
    (canAnswer || part.approval?.prompt) ? (
      <ToolFallbackApproval
        addResult={part.addResult}
        resume={part.resume}
        respondToApproval={part.respondToApproval}
        status={part.status}
        interrupt={part.interrupt}
        approval={part.approval}
      />
    ) : undefined;
  const result =
    showError || part.result !== undefined ? (
      <>
        {showError && <ToolFallbackError status={part.status} />}
        {part.result !== undefined &&
          (typeof part.result === "string" ? (
            <p className="m-0 whitespace-pre-wrap">{part.result}</p>
          ) : (
            <pre className="m-0 overflow-x-auto whitespace-pre-wrap">
              {formatUnknownValue(part.result, 2)}
            </pre>
          ))}
      </>
    ) : undefined;
  return (
    <ContentComponents.Provider value={contentComponents}>
      <TaskCard
        data-tool-call-id={part.toolCallId}
        label={taskLabel(part.toolName, part.args)}
        meta={taskMeta(part.args)}
        state={taskStateOf(part.status, part.isError)}
        elapsed={elapsed === undefined ? undefined : formatElapsed(elapsed)}
        actions={hideActions ? undefined : actions}
        result={result}
      >
        {view?.subagents.has(part.toolCallId) || part.messages?.length ? (
          <ActionPolicy.Provider value={EMPTY_ACTION_POLICY}>
            <TaskTranscript view={view} toolCallId={part.toolCallId} />
          </ActionPolicy.Provider>
        ) : undefined}
      </TaskCard>
    </ContentComponents.Provider>
  );
}

/** Render the official grouping's original indices; no task discovery or storage. */
export function TaskGroupContent({
  group,
  contentComponents,
  historyReadOnly = false,
  externallyOwnedToolCallIds = EMPTY_ACTION_POLICY.ownedToolCallIds,
}: {
  group: MessagePrimitive.GroupedParts.GroupPart;
  contentComponents?: PartComponents;
  historyReadOnly?: boolean;
  externallyOwnedToolCallIds?: ReadonlySet<string>;
}) {
  const components = useMemo(
    () => ({
      ...contentComponents,
      ChainOfThought: undefined,
      tools: { ...contentComponents?.tools, Fallback: TaskTool },
    }),
    [contentComponents],
  );
  return (
    <ActionPolicy.Provider
      value={{ historyReadOnly, ownedToolCallIds: externallyOwnedToolCallIds }}
    >
      <ContentComponents.Provider value={contentComponents}>
        <div className="flex min-w-0 flex-col gap-2">
          {group.indices.map((index) => (
            <MessagePrimitive.PartByIndex
              key={index}
              index={index}
              components={components}
            />
          ))}
        </div>
      </ContentComponents.Provider>
    </ActionPolicy.Provider>
  );
}
