"use client";

import { createContext, useContext, useMemo, type ComponentProps } from "react";
import {
  MessagePartPrimitive,
  MessagePrimitive,
  groupPartByType,
  useAuiState,
  type ToolCallMessagePartComponent,
  type SourceMessagePartComponent,
} from "@assistant-ui/react";
import { isMcpAppUri } from "@assistant-ui/core";
import { MessagePartComponent } from "@assistant-ui/core/react";
import { TaskCard } from "@/components/assistant-ui/elements/task-card";
import {
  taskLabel,
  taskMeta,
  taskStateOf,
  useTaskElapsed,
  formatElapsed,
} from "@/components/assistant-ui/utils/task";
import { MarkdownText } from "@/components/assistant-ui/elements/markdown-text";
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
type GroupBy = ComponentProps<typeof MessagePrimitive.GroupedParts>["groupBy"];
const ordinaryGroups = groupPartByType({
  reasoning: ["group-reasoning"],
  "tool-call": ["group-tool"],
  "standalone-tool-call": [],
});

/** Official task dispatch criteria, expressed as a public grouping configuration. */
export const taskPresentationGroupBy: GroupBy = (part, context) => {
  if (
    part.type === "tool-call" &&
    part.messages !== undefined &&
    !context.toolUIs?.[part.toolName]?.length &&
    !isMcpAppUri(part.mcp?.app?.resourceUri)
  )
    return ["group-task"];
  return ordinaryGroups(part, context);
};
const ContentComponents = createContext<PartComponents | undefined>(undefined);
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
function ReasoningLeaf() {
  return (
    <ReasoningText>
      <MarkdownText />
    </ReasoningText>
  );
}
function NestedMessage() {
  const contentComponents = useContext(ContentComponents);
  const components = useMemo(
    () => ({
      Text: MarkdownText,
      Reasoning: ReasoningLeaf,
      File,
      Image,
      Source,
      ...contentComponents,
      ChainOfThought: undefined,
      tools: { ...contentComponents?.tools, Fallback: NativeTool },
    }),
    [contentComponents],
  );
  return (
    <MessagePrimitive.Root className="flex min-w-0 flex-col gap-1 text-xs leading-relaxed">
      <MessagePrimitive.GroupedParts
        groupBy={taskPresentationGroupBy}
        indicator="never"
      >
        {({ part, children }) => {
          if (part.type === "group-task")
            return (
              <TaskGroupPresentation
                group={part}
                contentComponents={contentComponents}
              />
            );
          if (part.type === "group-tool")
            return (
              <ToolGroupRoot>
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
          if (part.type === "indicator") return <></>;
          return <MessagePartComponent components={components} />;
        }}
      </MessagePrimitive.GroupedParts>
    </MessagePrimitive.Root>
  );
}
function NativeTool(props: ComponentProps<ToolCallMessagePartComponent>) {
  const components = useContext(ContentComponents);
  const policy = useContext(ActionPolicy);
  const registered = useAuiState(
    (state) => state.tools.toolUIs[props.toolName]?.length ?? 0,
  );
  if (
    props.messages !== undefined &&
    !registered &&
    !isMcpAppUri(props.mcp?.app?.resourceUri)
  )
    return (
      <TaskCardPresentation
        {...props}
        contentComponents={components}
        hideActions={
          policy.historyReadOnly ||
          policy.ownedToolCallIds.has(props.toolCallId)
        }
      />
    );
  const tools = components?.tools;
  const Fallback =
    tools && "Override" in tools
      ? tools.Override
      : (tools?.Fallback ?? ToolFallback);
  return <Fallback {...props} />;
}

export function TaskCardPresentation({
  contentComponents,
  hideActions = false,
  ...part
}: ComponentProps<ToolCallMessagePartComponent> & {
  contentComponents?: PartComponents;
  hideActions?: boolean;
}) {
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
        label={taskLabel(part.toolName, part.args)}
        meta={taskMeta(part.args)}
        state={taskStateOf(part.status, part.isError)}
        elapsed={elapsed === undefined ? undefined : formatElapsed(elapsed)}
        actions={hideActions ? undefined : actions}
        result={result}
      >
        {part.messages?.length ? (
          <ActionPolicy.Provider value={EMPTY_ACTION_POLICY}>
            <MessagePartPrimitive.Messages
              components={{ Message: NestedMessage }}
            />
          </ActionPolicy.Provider>
        ) : undefined}
      </TaskCard>
    </ContentComponents.Provider>
  );
}

/** Keep original message indices and part scopes; never render group.children again. */
export function TaskGroupPresentation({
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
  const keys = useAuiState((state) =>
    group.indices
      .map((index) => {
        const part = state.message.parts[index];
        return part?.type === "tool-call" ? part.toolCallId : String(index);
      })
      .join("\u001f"),
  ).split("\u001f");
  const components = useMemo(
    () => ({
      ...contentComponents,
      ChainOfThought: undefined,
      tools: { ...contentComponents?.tools, Fallback: NativeTool },
    }),
    [contentComponents],
  );
  return (
    <ActionPolicy.Provider
      value={{ historyReadOnly, ownedToolCallIds: externallyOwnedToolCallIds }}
    >
      <ContentComponents.Provider value={contentComponents}>
        <div className="flex min-w-0 flex-col gap-2">
          {group.indices.map((index, position) => (
            <MessagePrimitive.PartByIndex
              key={keys[position]}
              index={index}
              components={components}
            />
          ))}
        </div>
      </ContentComponents.Provider>
    </ActionPolicy.Provider>
  );
}
