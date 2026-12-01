"use client";

import {
  ThreadReadOnlyContext as ReadOnlyContext,
  useThreadReadOnly,
} from "./thread-readonly";

import { PluginReferenceIcon } from "@/features/plugins/components/plugins/plugin-icon";
import { ComposerPackageMenus } from "@/features/plugins/components/composer-package-menus";
import { ThreadMcpStatus } from "@/features/chat/components/thread-mcp-status";
import { useComposerSteer, type ComposerSteerTarget } from "@/features/chat/hooks/use-composer-steer";
import { useLexicalComposerContext } from "@lexical/react/LexicalComposerContext";
import { COMMAND_PRIORITY_NORMAL, KEY_ENTER_COMMAND } from "lexical";
import { createSubagentClient } from "@/features/plugins/agent-client";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import {
  LexicalComposerInput,
  type DirectiveChipProps,
} from "@assistant-ui/react-lexical";
import {
  useCaptureAttachmentInput,
  usePasteAttachmentInput,
} from "@/features/attachments/hooks/use-chat-attachment-adapter";
import { useAttachmentResource } from "@/features/attachments/hooks/use-attachment-resource";
import { ComposerTriggerPopover } from "./composer-trigger-popover.aui";
import { ComposerLayoutContext, ComposerRunControlContext, ComposerSend } from "./composer";
import { createDirectiveText } from "./directive-text.aui";

import {
  ComposerAttachments,
  UserMessageAttachments,
} from "@/components/assistant-ui/elements/attachment.aui";
import { ConversationMapAui } from "@/components/assistant-ui/elements/conversation-map.aui";
import { ModelSelector } from "@/components/assistant-ui/elements/model-selector.aui";
import {
  EmptyState,
  EmptyStateGreeting,
} from "@/components/assistant-ui/elements/empty-state";
import { File } from "@/components/assistant-ui/elements/file";
import { ThreadFollowupSuggestions } from "@/components/assistant-ui/elements/follow-up-suggestions.aui";
import { Image } from "@/components/assistant-ui/elements/image";
import { MarkdownText } from "@/components/assistant-ui/elements/markdown-text";
import {
  CopyMessageAction,
  MessageActions,
} from "@/components/assistant-ui/elements/message-actions";
import {
  Reasoning,
  ReasoningRoot,
  ReasoningTrigger,
  ReasoningContent,
  ReasoningText,
} from "@/components/assistant-ui/elements/reasoning.aui";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { TodoListCard } from "@/components/assistant-ui/elements/todo-list";
import {
  ToolGroupContent,
  ToolGroupRoot,
  ToolGroupTrigger,
} from "@/components/assistant-ui/elements/tool-group.aui";
import { TooltipIconButton } from "@/components/assistant-ui/elements/tooltip-icon-button";
import { TypingIndicator } from "@/components/assistant-ui/elements/typing-indicator";
import {
  ghostButton,
  inkButton,
  paper,
} from "@/components/assistant-ui/elements/surfaces";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import type { paths as AgentAttachmentPaths } from "@/features/attachments/control/attachments-contract.generated";
import { createComposerRunConfig } from "@/features/chat/composer-run-config";
import { ModelIcon } from "@lobehub/icons";
import {
  ActionBarPrimitive,
  AuiIf,
  type AssistantState,
  ComposerPrimitive,
  ErrorPrimitive,
  MessagePrimitive,
  groupPartByType,
  ThreadPrimitive,
  type FileMessagePartComponent,
  type ImageMessagePartComponent,
  type ToolCallMessagePartComponent,
  type TextMessagePartComponent,
  useAuiState,
  useAui,
  unstable_defaultDirectiveFormatter,
  unstable_useMentionAdapter,
  unstable_useTriggerPopoverRootContext,
  type Unstable_Mention,
} from "@assistant-ui/react";
import {
  Boxes,
  Bot,
  ArrowDownIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  MicIcon,
  GlobeIcon,
  PaperclipIcon,
  PencilIcon,
  PlayIcon,
  PlusIcon,
  SquareIcon,
} from "lucide-react";
import {
  createContext,
  Fragment,
  useContext,
  useMemo,
  useRef,
  useCallback,
  useLayoutEffect,
  useEffect,
  useEffectEvent,
  useSyncExternalStore,
  useState,
  type ComponentType,
  type ComponentProps,
  type ElementType,
  type FC,
  type PropsWithChildren,
  type ReactNode,
} from "react";

export type ThreadGroupPart = MessagePrimitive.GroupedParts.GroupPart;

/**
 * Optional component overrides for the thread. `AssistantMessage` and
 * `Welcome` replace whole sections; the remaining slots override how the
 * assistant message renders tool calls and part groups. Tool UIs registered
 * by name (toolkit `render`, `useAssistantDataUI`) take precedence over
 * `ToolFallback`.
 */
export type ThreadComponents = {
  UserMessage?: ElementType | undefined;
  UserMessageProps?: object;
  AssistantMessage?: ElementType | undefined;
  AssistantMessageProps?: object;
  Welcome?: ComponentType | undefined;
  ComposerFooter?: ComponentType | undefined;
  TranscriptFooter?: ElementType | undefined;
  TranscriptFooterProps?: object;
  ComposerActionBarLeading?: ComponentType | undefined;
  ComposerContextUsage?: ComponentType | undefined;
  ViewportFooterInteraction?: ElementType | undefined;
  ViewportFooterInteractionProps?: object;
  TaskGroup?: ComponentType<{ group: ThreadGroupPart }>;
  ToolFallback?: ToolCallMessagePartComponent | undefined;
  Text?: TextMessagePartComponent | undefined;
  ToolGroup?:
    ComponentType<PropsWithChildren<{ group: ThreadGroupPart }>> | undefined;
};

type ReferenceProps = {
  mcpConnection?: AgentServerConnection;
  mcpThreadId?: string;
  skillItems?: readonly Unstable_Mention[];
  pluginItems?: readonly Unstable_Mention[];
  skillsLoading?: boolean;
  pluginsLoading?: boolean;
  skillsError?: string;
  pluginsError?: string;
  onRefreshReferences?: () => Promise<void>;
};

export type ThreadProps = ReferenceProps & {
  readOnly?: boolean;
  viewportPreferences?: {
    scrollTop: number;
    onScrollTop: (value: number) => void;
  };
  components?: ThreadComponents | undefined;
  autoFocus?: boolean | undefined;
  modelSelection?: ComposerModelSelectionState | undefined;
  webAccess?: ComposerWebAccessState | undefined;
  sendDisabledReason?: string | undefined;
  steerTarget?: ComposerSteerTarget;
  steerDisabledReason?: string;
};

export type ComposerWebAccessState = {
  readonly enabled: boolean;
  readonly setEnabled: (enabled: boolean) => void;
};

type AgentModelId = NonNullable<
  AgentAttachmentPaths["/attachments/capabilities"]["get"]["parameters"]["query"]["model"]
>;
type AgentReasoningEffort = "low" | "medium" | "high" | "xhigh" | "max";
type ComposerModelSelection = {
  readonly model: AgentModelId;
  readonly reasoningEffort: AgentReasoningEffort;
};
type ComposerModelSelectionState = {
  readonly selection: ComposerModelSelection;
  readonly setSelection: (selection: ComposerModelSelection) => void;
};

const MODEL_OPTIONS: readonly {
  readonly id: AgentModelId;
  readonly name: string;
  readonly efforts: readonly {
    readonly id: AgentReasoningEffort;
    readonly name: string;
  }[];
  readonly defaultEffort: AgentReasoningEffort;
}[] = [
  {
    id: "deepseek:deepseek-flash",
    name: "DeepSeek Flash",
    efforts: [
      { id: "low", name: "Low" },
      { id: "high", name: "High" },
      { id: "max", name: "Max" },
    ],
    defaultEffort: "high",
  },
  {
    id: "deepseek:deepseek-v4-pro",
    name: "DeepSeek V4 Pro",
    efforts: [
      { id: "high", name: "High" },
      { id: "max", name: "Max" },
    ],
    defaultEffort: "high",
  },
  {
    id: "openai:gpt-6-luna",
    name: "GPT-6 Luna",
    efforts: [
      { id: "low", name: "Low" },
      { id: "medium", name: "Med" },
      { id: "high", name: "High" },
      { id: "xhigh", name: "XHigh" },
      { id: "max", name: "Max" },
    ],
    defaultEffort: "medium",
  },
  {
    id: "openai:gpt-6.1-terra",
    name: "GPT-6.1 Terra",
    efforts: [
      { id: "low", name: "Low" },
      { id: "medium", name: "Med" },
      { id: "high", name: "High" },
      { id: "xhigh", name: "XHigh" },
      { id: "max", name: "Max" },
    ],
    defaultEffort: "medium",
  },
];

const messageGroupBy = groupPartByType({
  reasoning: ["group-chainOfThought", "group-reasoning"],
  "tool-call": ["group-chainOfThought", "group-tool"],
  "standalone-tool-call": [],
});

type ThreadGroupKey =
  "group-chainOfThought" | "group-reasoning" | "group-tool" | "group-task";

const TASK_GROUP_PATH: readonly ThreadGroupKey[] = [
  "group-chainOfThought",
  "group-task",
];

const taskAwareGroupBy = (
  part: Parameters<typeof messageGroupBy>[0],
  context?: Parameters<typeof messageGroupBy>[1],
): readonly ThreadGroupKey[] => {
  const path = messageGroupBy(part, context);
  return part.type === "tool-call" &&
    part.messages !== undefined &&
    path.length > 0 &&
    !context?.toolUIs?.[part.toolName]?.length
    ? TASK_GROUP_PATH
    : path;
};
const EMPTY_COMPONENTS: ThreadComponents = {};

const ThreadComponentsContext =
  createContext<ThreadComponents>(EMPTY_COMPONENTS);

type EditComposerOptions = ReferenceProps &
  Pick<ThreadProps, "sendDisabledReason" | "modelSelection" | "webAccess">;
const EditComposerContext = createContext<EditComposerOptions>({});
const renderMessage = () => <ThreadMessage />;

// A switched thread that is still fetching its history: skeleton, not welcome.
const isHistoryLoadingView = (s: AssistantState) =>
  s.thread.messages.length === 0 &&
  s.thread.isLoading &&
  !s.thread.isDisabled &&
  !s.threads.isLoading;

const ThreadHistorySkeleton: FC = () => (
  <div
    data-slot="aui_thread-history-skeleton"
    role="status"
    className="animate-in fade-in fill-mode-both flex flex-col gap-y-6 [animation-delay:150ms] [animation-duration:200ms]"
  >
    <span className="sr-only">Loading conversation</span>
    <Skeleton className="ml-auto h-9 w-2/5 rounded-xl motion-reduce:animate-none" />
    <div className="flex flex-col gap-y-2">
      <Skeleton className="h-4 w-11/12 motion-reduce:animate-none" />
      <Skeleton className="h-4 w-4/5 motion-reduce:animate-none" />
      <Skeleton className="h-4 w-3/5 motion-reduce:animate-none" />
    </div>
    <Skeleton className="ml-auto h-9 w-1/3 rounded-xl motion-reduce:animate-none" />
    <div className="flex flex-col gap-y-2">
      <Skeleton className="h-4 w-10/12 motion-reduce:animate-none" />
      <Skeleton className="h-4 w-2/3 motion-reduce:animate-none" />
    </div>
  </div>
);

export const Thread: FC<ThreadProps> = ({
  components = EMPTY_COMPONENTS,
  autoFocus = true,
  readOnly = false,
  viewportPreferences,
  modelSelection,
  webAccess,
  sendDisabledReason,
  steerTarget,
  steerDisabledReason,
  ...references
}) => {
  const isEmpty = useAuiState((s) => s.thread.isEmpty);

  return (
    <ReadOnlyContext.Provider value={readOnly}>
      <ThreadComponentsContext.Provider value={components}>
        <ThreadRoot
          {...references}
          viewportPreferences={viewportPreferences}
          isEmpty={isEmpty}
          autoFocus={autoFocus}
          modelSelection={modelSelection}
          webAccess={webAccess}
          sendDisabledReason={sendDisabledReason}
          steerTarget={steerTarget}
          steerDisabledReason={steerDisabledReason}
        />
      </ThreadComponentsContext.Provider>
    </ReadOnlyContext.Provider>
  );
};

const ThreadRoot: FC<
  ReferenceProps & {
    viewportPreferences?: ThreadProps["viewportPreferences"];
    isEmpty: boolean;
    autoFocus: boolean;
    modelSelection?: ComposerModelSelectionState;
    webAccess?: ComposerWebAccessState;
    sendDisabledReason?: string;
    steerTarget?: ComposerSteerTarget;
    steerDisabledReason?: string;
  }
> = ({
  isEmpty,
  viewportPreferences,
  autoFocus,
  modelSelection,
  webAccess,
  sendDisabledReason,
  steerTarget,
  steerDisabledReason,
  ...references
}) => {
  const readOnly = useThreadReadOnly();
  const viewportNode = useRef<HTMLDivElement | null>(null);
  const restoreScroll = useRef({
    top: viewportPreferences?.scrollTop,
    pending: (viewportPreferences?.scrollTop ?? 0) > 0,
  });
  const bindViewport = useCallback((node: HTMLDivElement | null) => {
    viewportNode.current = node;
  }, []);
  const restoreViewport = useCallback(() => {
    const node = viewportNode.current;
    const restore = restoreScroll.current;
    if (!node || !restore.pending || restore.top === undefined) return;
    const maximum = Math.max(0, node.scrollHeight - node.clientHeight);
    node.scrollTop = Math.min(restore.top, maximum);
    if (maximum >= restore.top) restore.pending = false;
  }, []);
  useLayoutEffect(() => {
    restoreViewport();
    const content = viewportNode.current?.querySelector(
      '[data-slot="aui_thread-content"]',
    );
    if (
      !restoreScroll.current.pending ||
      !content ||
      typeof ResizeObserver === "undefined"
    )
      return;
    const observer = new ResizeObserver(restoreViewport);
    observer.observe(content);
    return () => observer.disconnect();
  }, [restoreViewport]);
  const {
    Welcome = ThreadWelcome,
    ComposerFooter: ComposerFooterComponent,
    TranscriptFooter,
    TranscriptFooterProps,
    ComposerActionBarLeading,
    ComposerContextUsage,
    ViewportFooterInteraction = Fragment,
    ViewportFooterInteractionProps,
  } = useContext(ThreadComponentsContext);
  const {
    skillItems,
    pluginItems,
    skillsLoading,
    pluginsLoading,
    skillsError,
    pluginsError,
    onRefreshReferences,
  } = references;
  const editOptions = useMemo<EditComposerOptions>(
    () => ({
      skillItems,
      pluginItems,
      skillsLoading,
      pluginsLoading,
      skillsError,
      pluginsError,
      onRefreshReferences,
      sendDisabledReason,
      modelSelection,
      webAccess,
    }),
    [
      skillItems,
      pluginItems,
      skillsLoading,
      pluginsLoading,
      skillsError,
      pluginsError,
      onRefreshReferences,
      sendDisabledReason,
      modelSelection,
      webAccess,
    ],
  );

  return (
    <ThreadPrimitive.Root
      className="aui-root aui-thread-root bg-background @container flex h-full w-full min-w-0 flex-col"
      style={{
        ["--thread-min-width" as string]: "min(100%, 22rem)",
        ["--thread-max-width" as string]: "50rem",
        ["--composer-min-width" as string]: "min(100%, 20rem)",
        ["--composer-max-width" as string]: "48rem",
        ["--composer-bg" as string]: "var(--color-card)",
        ["--composer-radius" as string]: "var(--ds-radius-xxlarge)",
        ["--composer-padding" as string]: "var(--ds-space-100)",
      }}
    >
      <ThreadPrimitive.Viewport
        ref={bindViewport}
        onScroll={(event) => {
          if (!restoreScroll.current.pending)
            viewportPreferences?.onScrollTop(event.currentTarget.scrollTop);
        }}
        onWheel={() => {
          restoreScroll.current.pending = false;
        }}
        onPointerDown={() => {
          restoreScroll.current.pending = false;
        }}
        turnAnchor="top"
        autoScroll
        data-slot="aui_thread-viewport"
        className="relative flex flex-1 flex-col overflow-x-auto overflow-y-scroll scroll-smooth"
      >
        <ConversationMapAui side="left" className="hidden @4xl:block" />
        <div
          data-slot="aui_thread-content"
          className={cn(
            "mx-auto flex w-full min-w-(--thread-min-width) max-w-(--thread-max-width) flex-1 flex-col px-4 pt-4",
            isEmpty && "justify-center",
          )}
        >
          <AuiIf condition={isHistoryLoadingView}>
            <ThreadHistorySkeleton />
          </AuiIf>

          <div
            data-slot="aui_message-group"
            className="mb-14 flex flex-col gap-y-6 empty:hidden"
          >
            <EditComposerContext.Provider value={editOptions}>
              <ThreadPrimitive.Messages>
                {renderMessage}
              </ThreadPrimitive.Messages>
            </EditComposerContext.Provider>
            {TranscriptFooter && (
              <TranscriptFooter {...TranscriptFooterProps} />
            )}
          </div>

          <ThreadPrimitive.ViewportFooter
            className={cn(
              "aui-thread-viewport-footer bg-background flex flex-col gap-4 overflow-visible pb-4 md:pb-6",
              !isEmpty &&
                "sticky bottom-0 mt-auto rounded-t-(--composer-radius)",
            )}
          >
            <AuiIf condition={(s) => !s.thread.isEmpty}>
              <ThreadViewportControl />
            </AuiIf>
            {!readOnly && (
              <ViewportFooterInteraction {...ViewportFooterInteractionProps}>
                <AuiIf condition={(s) => s.thread.isEmpty}>
                  <EmptyState className="mx-auto w-full min-w-(--composer-min-width) max-w-(--composer-max-width)">
                    <Welcome />
                    <Composer
                      {...references}
                      autoFocus={autoFocus}
                      modelSelection={modelSelection}
                      webAccess={webAccess}
                      sendDisabledReason={sendDisabledReason}
                      steerTarget={steerTarget}
                      steerDisabledReason={steerDisabledReason}
                      actionBarLeading={ComposerActionBarLeading}
                      contextUsage={ComposerContextUsage}
                      footer={ComposerFooterComponent}
                    />
                  </EmptyState>
                </AuiIf>
                <AuiIf condition={(s) => !s.thread.isEmpty}>
                  <>
                    <ThreadFollowupSuggestions />
                    <div className="mx-auto flex w-full min-w-0 max-w-(--composer-max-width) flex-col gap-(--ds-space-050)">
                      <TodoListCard />
                      <Composer
                        {...references}
                        autoFocus={autoFocus}
                        modelSelection={modelSelection}
                        webAccess={webAccess}
                        sendDisabledReason={sendDisabledReason}
                        steerTarget={steerTarget}
                        steerDisabledReason={steerDisabledReason}
                        actionBarLeading={ComposerActionBarLeading}
                        contextUsage={ComposerContextUsage}
                      />
                    </div>
                  </>
                </AuiIf>
              </ViewportFooterInteraction>
            )}
          </ThreadPrimitive.ViewportFooter>
        </div>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
};

const ScopedEditComposer: FC = () => {
  const options = useContext(EditComposerContext);
  return <EditComposer {...options} />;
};

const ThreadMessage: FC = () => {
  const {
    AssistantMessage: AssistantMessageComponent = DefaultAssistantMessage,
    AssistantMessageProps,
    UserMessage: UserMessageComponent = UserMessage,
    UserMessageProps,
  } = useContext(ThreadComponentsContext);
  const role = useAuiState((s) => s.message.role);
  const isEditing = useAuiState((s) => s.message.composer.isEditing);

  const readOnly = useThreadReadOnly();
  if (isEditing && !readOnly) return <ScopedEditComposer />;
  if (role === "user") return <UserMessageComponent {...UserMessageProps} />;
  return <AssistantMessageComponent {...AssistantMessageProps} />;
};

const ThreadViewportControl: FC = () => {
  return (
    <div className="absolute -top-12 left-1/2 z-10 -translate-x-1/2">
      <ThreadScrollToBottom />
    </div>
  );
};

const ThreadScrollToBottom: FC = () => {
  const isRunning = useAuiState((s) => s.thread.isRunning);

  return (
    <ThreadPrimitive.ScrollToBottom
      render={
        isRunning ? (
          <button
            type="button"
            className="aui-thread-typing-indicator flex cursor-pointer items-center justify-center rounded-full border-0 bg-transparent p-0 shadow-none transition-opacity disabled:invisible focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            aria-label="回到底部"
          />
        ) : (
          <TooltipIconButton
            tooltip="回到底部"
            variant="outline"
            className="aui-thread-scroll-to-bottom dark:border-border dark:bg-background dark:hover:bg-accent rounded-full p-4 disabled:invisible"
          />
        )
      }
    >
      {isRunning ? (
        <TypingIndicator
          className="aui-thread-typing-indicator"
          announce={false}
        />
      ) : (
        <ArrowDownIcon />
      )}
    </ThreadPrimitive.ScrollToBottom>
  );
};

const ThreadWelcome: FC = () => {
  return <EmptyStateGreeting>今天我能帮你做什么？</EmptyStateGreeting>;
};

const LEXICAL_INPUT_CLASS =
  "aui-composer-input relative min-h-11 max-h-72 w-full bg-transparent px-3 text-body-large leading-6 [&_.aui-lexical-input]:min-h-11 [&_.aui-lexical-input]:outline-none [&_.aui-lexical-placeholder]:pointer-events-none [&_.aui-lexical-placeholder]:absolute [&_.aui-lexical-placeholder]:top-0 [&_.aui-lexical-placeholder]:text-muted-foreground";
const EMPTY_MENTIONS: readonly Unstable_Mention[] = [];
const REFERENCE_ICONS = {
  skill: Boxes,
};
function ReferenceChip({
  directiveId,
  directiveType,
  label,
}: DirectiveChipProps) {
  return (
    <span
      className="aui-directive-chip inline-flex max-w-full items-center gap-1 rounded-md bg-[var(--ds-background-selected)] px-1 py-0.5 align-baseline text-sm font-medium leading-5 text-[var(--ds-text-selected)]"
      data-directive-type={directiveType}
      data-directive-id={directiveId}
    >
      {directiveType === "plugin" ? (
        <PluginReferenceIcon id={directiveId} className="size-3.5" />
      ) : directiveType === "skill" ? (
        <Boxes aria-hidden="true" className="size-3.5 shrink-0" />
      ) : directiveType === "subagent" ? (
        <Bot aria-hidden="true" className="size-3.5 shrink-0" />
      ) : null}
      <span className="aui-directive-chip-label">{label}</span>
    </span>
  );
}
const UserDirectiveText = createDirectiveText(
  unstable_defaultDirectiveFormatter,
  { iconMap: { skill: Boxes, plugin: PluginReferenceIcon, subagent: Bot } },
);

function ReferenceTriggers({
  skillItems = EMPTY_MENTIONS,
  pluginItems = EMPTY_MENTIONS,
  skillsLoading,
  pluginsLoading,
  skillsError,
  pluginsError,
  onRefreshReferences,
  mcpConnection,
  mcpThreadId,
}: ReferenceProps) {
  const skills = unstable_useMentionAdapter({
    items: skillItems,
    includeModelContextTools: false,
  });
  const [roles, setRoles] = useState<readonly Unstable_Mention[]>(EMPTY_MENTIONS);
  const pluginIcons = useMemo(
    () =>
      Object.fromEntries(
        [["subagent", Bot], ...pluginItems.map((item) => [
          item.id,
          function ReferenceIcon({ className }: { className?: string }) {
            return <PluginReferenceIcon id={item.id} className={className} />;
          },
        ])],
      ),
    [pluginItems],
  );
  const root = unstable_useTriggerPopoverRootContext();
  const active = useSyncExternalStore(
    root.subscribeAria,
    root.getActiveAria,
    () => null,
  );
  const popoverId = active?.popoverId;
  useEffect(() => {
    if (!mcpConnection || !popoverId) return;
    const controller = new AbortController();
    void createSubagentClient(mcpConnection).roles(controller.signal).then(
      ({ roles }) => {
        if (!controller.signal.aborted) setRoles(roles.map((role) => ({
          id: role.id, type: "subagent", label: role.name, description: role.description,
          icon: "subagent", metadata: { section: "子智能体", source: role.sourceName ?? "内置" },
        })));
      },
      () => { if (!controller.signal.aborted) setRoles(EMPTY_MENTIONS); },
    );
    return () => controller.abort();
  }, [mcpConnection, popoverId]);
  const mentions = useMemo(
    () => [...pluginItems.map((item) => ({
      ...item, metadata: { ...item.metadata, section: "插件" },
    })), ...roles],
    [pluginItems, roles],
  );
  const plugins = unstable_useMentionAdapter({
    items: mentions,
    includeModelContextTools: false,
  });
  const [mcpPopover, setMcpPopover] = useState<{ popoverId: string; threadId: string }>();
  const showMcp = mcpPopover?.popoverId === popoverId && mcpPopover?.threadId === mcpThreadId;
  const refresh = useEffectEvent(() => {
    void onRefreshReferences?.();
  });
  useEffect(() => {
    if (popoverId) refresh();
  }, [popoverId]);
  return (
    <>
      <ComposerTriggerPopover
        char="/"
        aria-label="技能"
        {...skills}
        leading={mcpConnection && mcpThreadId && popoverId && !showMcp ? (
          <button type="button" className="mx-1 flex items-center gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-accent focus:bg-accent"
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => setMcpPopover({ popoverId, threadId: mcpThreadId })}>
            <PaperclipIcon className="size-3.5" /> MCP
            <span className="text-muted-foreground">显示 MCP 服务器状态</span>
            <ChevronRightIcon className="ml-auto size-3.5" />
          </button>
        ) : undefined}
        listOverride={showMcp && mcpConnection && mcpThreadId ? <>
          <button type="button" className="flex items-center gap-1 px-3 py-1.5 text-sm hover:bg-accent"
            onMouseDown={(event) => event.preventDefault()} onClick={() => setMcpPopover(undefined)}>
            <ChevronLeftIcon className="size-3.5" /> 返回
          </button>
          <ThreadMcpStatus connection={mcpConnection} threadId={mcpThreadId} />
        </> : undefined}
        iconMap={REFERENCE_ICONS}
        isLoading={skillsLoading}
        emptyItemsLabel={skillsError ?? "没有可用的匹配技能"}
        loadingLabel="正在读取技能…"
      />
      <ComposerTriggerPopover
        char="@"
        aria-label="插件与子智能体"
        {...plugins}
        iconMap={pluginIcons}
        isLoading={pluginsLoading}
        emptyItemsLabel={pluginsError ?? "没有可用的匹配插件"}
        loadingLabel="正在读取插件…"
      />
    </>
  );
}

const Composer: FC<
  ReferenceProps & {
    autoFocus: boolean;
    modelSelection?: ComposerModelSelectionState;
    webAccess?: ComposerWebAccessState;
    sendDisabledReason?: string;
    steerTarget?: ComposerSteerTarget;
    steerDisabledReason?: string;
    actionBarLeading?: ComponentType;
    contextUsage?: ComponentType | undefined;
    footer?: ComponentType;
  }
> = ({
  autoFocus,
  modelSelection,
  webAccess,
  sendDisabledReason,
  steerTarget,
  steerDisabledReason,
  actionBarLeading,
  contextUsage,
  footer: Footer,
  ...references
}) => {
  const captureAttachmentInput = useCaptureAttachmentInput();
  const pasteAttachmentInput = usePasteAttachmentInput();
  const aui = useAui();
  const running = useAuiState((state) => state.thread.isRunning);
  const { compact, waiting } = useContext(ComposerLayoutContext);
  const { cancellation, pause } = useContext(ComposerRunControlContext);
  const steer = useComposerSteer(steerTarget, steerDisabledReason);
  const canSteer = running && steerTarget && !pause?.pending && !cancellation?.pending;
  const model = modelSelection?.selection.model;
  const reasoningEffort = modelSelection?.selection.reasoningEffort;
  const webEnabled = webAccess?.enabled;
  useLayoutEffect(() => {
    if (model === undefined && webEnabled === undefined) return;
    aui.thread.composer().setRunConfig(
      createComposerRunConfig({
        model,
        reasoning_effort: reasoningEffort,
        web_access_enabled: webEnabled ?? false,
        user_time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      }),
    );
  }, [aui, model, reasoningEffort, webEnabled]);
  return (
    <div
      data-slot="aui-composer-shell"
      data-layout={compact ? "compact" : "expanded"}
      className="relative mx-auto w-full min-w-(--composer-min-width) max-w-(--composer-max-width)"
    >
      <ComposerPrimitive.Unstable_TriggerPopoverRoot>
        <ReferenceTriggers {...references} />
        <ComposerPrimitive.Root
          onSubmit={(event) => {
            if (waiting) {
              event.preventDefault();
            } else if (running) {
              event.preventDefault();
              if (canSteer) steer.submit();
            } else if (sendDisabledReason) event.preventDefault();
          }}
          className={cn(
            paper,
            "aui-composer-root relative z-10 flex w-full flex-col gap-0 rounded-[var(--ds-radius-xxlarge)]",
            compact ? "px-1.5 py-1" : "p-2.5",
          )}
        >
          <ComposerPrimitive.AttachmentDropzone
            className={cn(
              "w-full",
              compact
                ? "grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-1 [&>.aui-composer-attachments]:col-span-full [&>.aui-composer-attachments]:row-start-2"
                : "flex flex-col gap-2",
            )}
            onDropCapture={captureAttachmentInput}
            onPasteCapture={(event) => {
              const files = Array.from(event.clipboardData.files);
              if (!files.length || !pasteAttachmentInput) return;
              pasteAttachmentInput(files);
              if (!event.clipboardData.getData("text/plain"))
                event.preventDefault();
            }}
          >
            <AuiIf condition={(s) => s.thread.capabilities.attachments}>
              <ComposerAttachments />
            </AuiIf>
            <LexicalComposerInput
              placeholder="请输入消息…"
              className={cn(
                LEXICAL_INPUT_CLASS,
                compact &&
                  "col-start-2 row-start-1 max-h-8 min-h-8 overflow-auto px-1.5 py-1.5 text-body leading-5 [&_.aui-lexical-input]:min-h-5 [&_.aui-lexical-placeholder]:top-1.5",
              )}
              directiveChip={ReferenceChip}
              submitMode={waiting || running || sendDisabledReason ? "none" : "enter"}
              autoFocus={autoFocus && !waiting}
              enterKeyHint="send"
              aria-label="消息输入框"
              onInputCapture={steer.markEdited}
            >
              {canSteer && !waiting ? (
                <SteerEnter onSubmit={steer.submit} />
              ) : null}
            </LexicalComposerInput>
            <ComposerAction
              modelSelection={modelSelection}
              webAccess={webAccess}
              sendDisabledReason={sendDisabledReason}
              actionBarLeading={actionBarLeading}
              contextUsage={contextUsage}
              running={running}
              steer={canSteer && steer.showAction ? steer : undefined}
            />
            {!waiting && running && (steer.message || (steerTarget && steer.reason)) ? (
              <p role="status" className={compact && !steer.message ? "sr-only" : "col-span-full px-1 text-xs text-muted-foreground"}>
                {steer.message ?? steer.reason}
              </p>
            ) : null}
          </ComposerPrimitive.AttachmentDropzone>
        </ComposerPrimitive.Root>
      </ComposerPrimitive.Unstable_TriggerPopoverRoot>
      {Footer ? <Footer /> : null}
    </div>
  );
};

function SteerEnter({ onSubmit }: { onSubmit: () => void }) {
  const [editor] = useLexicalComposerContext();
  const submit = useEffectEvent(onSubmit);
  useEffect(
    () => editor.registerCommand(KEY_ENTER_COMMAND, (event) => {
      if (!event || event.isComposing || editor.isComposing() || event.shiftKey || event.ctrlKey || event.metaKey) return false;
      event.preventDefault();
      submit();
      return true;
    }, COMMAND_PRIORITY_NORMAL),
    [editor],
  );
  return null;
}

const ComposerAction: FC<{
  modelSelection?: ComposerModelSelectionState;
  webAccess?: ComposerWebAccessState;
  sendDisabledReason?: string;
  actionBarLeading?: ComponentType;
  contextUsage?: ComponentType | undefined;
  running: boolean;
  steer?: ReturnType<typeof useComposerSteer>;
}> = ({
  modelSelection,
  webAccess,
  sendDisabledReason,
  actionBarLeading: ActionBarLeading,
  contextUsage: ContextUsage,
  running,
  steer,
}) => {
  const canSend = useAuiState((s) => s.composer.canSend);
  const { compact, waiting } = useContext(ComposerLayoutContext);
  const { cancellation, pause } = useContext(ComposerRunControlContext);
  return (
    <div className={cn(
      "aui-composer-action-wrapper",
      compact ? "contents" : "relative flex min-w-0 items-center gap-2",
    )}>
      <div
        data-slot="aui-composer-left-actions"
        className={cn("flex min-w-0 items-center gap-1.5", compact && "col-start-1 row-start-1")}
      >
        <div
          data-slot="aui-composer-attachment-slot"
          className="flex size-8 shrink-0 items-center justify-center"
        >
          <ComposerAddMenu webAccess={webAccess} />
        </div>
        {ActionBarLeading ? <ActionBarLeading /> : null}
      </div>
      <div className={cn("ml-auto flex shrink-0 items-center gap-1.5", compact && "col-start-3 row-start-1")}>
        {ContextUsage ? <ContextUsage /> : null}
        {modelSelection ? (
          <ComposerModelSelector modelSelection={modelSelection} />
        ) : null}
        <AuiIf condition={(s) => s.thread.capabilities.dictation}>
          <AuiIf condition={(s) => s.composer.dictation == null}>
            <ComposerPrimitive.Dictate
              aria-label="开始语音输入"
              className={cn(ghostButton, "size-8")}
            >
              <MicIcon className="size-4" />
            </ComposerPrimitive.Dictate>
          </AuiIf>
          <AuiIf condition={(s) => s.composer.dictation != null}>
            <ComposerPrimitive.StopDictation
              aria-label="停止语音输入"
              className={cn(ghostButton, "size-8")}
            >
              <SquareIcon className="size-3 fill-current" />
            </ComposerPrimitive.StopDictation>
          </AuiIf>
        </AuiIf>
        {waiting ? (
          <ComposerSend
            streaming
            idle={false}
            aria-label="结束任务"
            disabled={waiting.stopping || !waiting.onStop}
            title="结束任务"
            onClick={waiting.onStop}
          />
        ) : steer ? (
          <ComposerSend
            type="submit"
            aria-label="补充指令"
            aria-busy={steer.pending}
            title="补充指令"
            streaming={false}
            idle={!steer.canSubmit}
            disabled={!steer.canSubmit}
          />
        ) : running ? (
          pause ? (
            <button
              type="button"
              aria-label={pause.paused ? "继续任务" : "暂停任务"}
              aria-busy={pause.pending}
              disabled={pause.disabled}
              className={cn(inkButton, "grid size-8 place-items-center rounded-full")}
              onClick={pause.toggle}
            >
              {pause.paused ? <PlayIcon className="size-3 fill-current" /> : <SquareIcon className="size-3 fill-current" />}
            </button>
          ) : (
            <ComposerCancelButton
              disabled={cancellation?.disabled}
              aria-busy={cancellation?.pending}
              onClick={cancellation?.onCancel}
            />
          )
        ) : (
          <ComposerPrimitive.Send
            aria-label="发送消息"
            aria-describedby={
              sendDisabledReason ? "composer-send-disabled-reason" : undefined
            }
            disabled={Boolean(sendDisabledReason)}
            render={
              <ComposerSend
                streaming={false}
                idle={!canSend || Boolean(sendDisabledReason)}
              />
            }
          />
        )}
      </div>
      {sendDisabledReason ? (
        <span id="composer-send-disabled-reason" className="sr-only">
          {sendDisabledReason}
        </span>
      ) : null}
    </div>
  );
};

const ComposerCancelButton: FC<
  ComponentProps<typeof ComposerPrimitive.Cancel>
> = (props) => (
  <ComposerPrimitive.Cancel
    aria-label="停止生成"
    className={cn(inkButton, "grid size-8 place-items-center rounded-full")}
    {...props}
  >
    <SquareIcon className="size-3 fill-current" />
  </ComposerPrimitive.Cancel>
);

const ComposerAddMenu: FC<{ webAccess?: ComposerWebAccessState }> = ({
  webAccess,
}) => {
  const captureAttachmentInput = useCaptureAttachmentInput();
  const attachments = useAuiState((s) => s.thread.capabilities.attachments);
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label="添加附件和功能"
        className={cn(ghostButton, "size-8")}
      >
        <PlusIcon className="size-4" />
      </DropdownMenuTrigger>
      <DropdownMenuContent side="top" align="start" className="w-52">
        {attachments ? (
          <>
            <DropdownMenuGroup>
              <DropdownMenuItem
                nativeButton
                render={
                  <ComposerPrimitive.AddAttachment
                    onClickCapture={captureAttachmentInput}
                  />
                }
              >
                <PaperclipIcon />
                上传和添加文件
              </DropdownMenuItem>
            </DropdownMenuGroup>
            <DropdownMenuSeparator />
          </>
        ) : null}
        <DropdownMenuGroup>
          <ComposerPackageMenus />
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuGroup>
          <DropdownMenuCheckboxItem
            checked={webAccess?.enabled ?? false}
            onCheckedChange={webAccess?.setEnabled}
            disabled={!webAccess}
            closeOnClick={false}
          >
            <GlobeIcon />
            联网搜索
          </DropdownMenuCheckboxItem>
          <AuiIf condition={(s) => s.thread.isRunning}>
            <p
              role="note"
              className="px-1.5 py-1 text-xs text-[var(--ds-text-subtle)]"
            >
              仅影响下一次发送
            </p>
          </AuiIf>
        </DropdownMenuGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
};

const ComposerModelSelector: FC<{
  modelSelection: ComposerModelSelectionState;
}> = ({ modelSelection }) => {
  const { compact } = useContext(ComposerLayoutContext);
  const { selection, setSelection } = modelSelection;
  const models = MODEL_OPTIONS.map((model) => ({
    ...model,
    icon: (
      <span aria-hidden="true" className="flex size-4 shrink-0">
        <ModelIcon
          model={model.id}
          type="color"
          size={16}
          className="!size-4"
        />
      </span>
    ),
  }));

  return (
    <ModelSelector
      models={models}
      value={selection.model}
      effort={selection.reasoningEffort}
      onValueChange={(modelId) => {
        const model = MODEL_OPTIONS.find((option) => option.id === modelId);
        if (!model) return;
        setSelection({
          model: model.id,
          reasoningEffort: model.defaultEffort,
        });
      }}
      onEffortChange={(reasoningEffort) => {
        const isSupported = MODEL_OPTIONS.some(
          (model) =>
            model.id === selection.model &&
            model.efforts.some((effort) => effort.id === reasoningEffort),
        );
        if (!isSupported) return;
        setSelection({
          model: selection.model,
          reasoningEffort: reasoningEffort as AgentReasoningEffort,
        });
      }}
      searchable={false}
      iconOnly={compact}
      variant="ghost"
      size="sm"
      align="end"
      side="top"
      className={compact ? "size-8 justify-center rounded-lg p-0" : "h-8 max-w-[15.5rem] rounded-lg px-2 text-body"}
      contentClassName="w-72"
    />
  );
};

const MessageError: FC = () => {
  return (
    <MessagePrimitive.Error>
      <ErrorPrimitive.Root className="aui-message-error-root border-[var(--ds-border-danger)] bg-[var(--ds-background-danger)] text-[var(--ds-text-danger)] mt-2 rounded-md border p-3 text-sm">
        <ErrorPrimitive.Message className="aui-message-error-message line-clamp-2" />
      </ErrorPrimitive.Root>
    </MessagePrimitive.Error>
  );
};

export function AssistantMessageShell({
  children,
  afterContent,
  actions,
}: PropsWithChildren<{ afterContent?: ReactNode; actions?: ReactNode }>) {
  const readOnly = useThreadReadOnly();
  const ACTION_BAR_PT = "pt-1.5";
  const ACTION_BAR_HEIGHT = `min-h-7.5 ${ACTION_BAR_PT}`;
  return (
    <MessagePrimitive.Root
      data-slot="aui_assistant-message-root"
      data-role="assistant"
      className="group/assistant-message fade-in slide-in-from-bottom-1 animate-in relative -mb-7.5 pb-7.5 duration-150 [contain-intrinsic-size:auto_200px] [content-visibility:auto]"
    >
      <div
        data-slot="aui_assistant-message-content"
        className="text-foreground px-2 text-sm leading-relaxed wrap-break-word"
      >
        {children}
        <MessageError />
      </div>
      {afterContent}
      <div
        data-slot="aui_assistant-message-footer"
        className={cn("ms-2 flex items-center", ACTION_BAR_HEIGHT)}
      >
        {!readOnly && (actions === undefined ? <MessageActions /> : actions)}
      </div>
    </MessagePrimitive.Root>
  );
}

export const DefaultAssistantMessage: FC = () => {
  const {
    ToolFallback: ToolFallbackComponent = ToolFallback,
    ToolGroup,
    TaskGroup,
    Text: TextComponent = MarkdownText,
  } = useContext(ThreadComponentsContext);
  const groupBy = TaskGroup ? taskAwareGroupBy : messageGroupBy;

  return (
    <AssistantMessageShell>
      <MessagePrimitive.GroupedParts indicator="never" groupBy={groupBy}>
        {({ part, children }) => {
          switch (part.type) {
            case "group-chainOfThought":
              return <>{children}</>;
            case "group-task":
              return TaskGroup ? <TaskGroup group={part} /> : <>{children}</>;
            case "group-tool":
              if (ToolGroup) {
                return <ToolGroup group={part}>{children}</ToolGroup>;
              }
              return (
                <ToolGroupRoot variant="ghost">
                  <ToolGroupTrigger
                    count={part.indices.length}
                    active={part.status.type === "running"}
                  />
                  <ToolGroupContent>{children}</ToolGroupContent>
                </ToolGroupRoot>
              );
            case "group-reasoning": {
              const active = part.status.type === "running";
              return (
                <ReasoningRoot streaming={active}>
                  <ReasoningTrigger active={active} />
                  <ReasoningContent aria-busy={active}>
                    <ReasoningText>{children}</ReasoningText>
                  </ReasoningContent>
                </ReasoningRoot>
              );
            }
            case "text":
              return <TextComponent {...part} />;
            case "reasoning":
              return <Reasoning {...part} />;
            case "tool-call":
              return part.toolUI ?? <ToolFallbackComponent {...part} />;
            case "data":
              return part.dataRendererUI;
            case "file":
              return (
                <div data-slot="aui_assistant-message-file" className="py-1">
                  <File {...part} />
                </div>
              );
            case "image":
              return (
                <div data-slot="aui_assistant-message-image" className="py-1">
                  <Image {...part} />
                </div>
              );
            case "indicator":
              return null;
            default:
              return null;
          }
        }}
      </MessagePrimitive.GroupedParts>
    </AssistantMessageShell>
  );
};

const AuthenticatedUserFilePart: FC<{ id: string; filename?: string }> = ({
  id,
  filename,
}) => {
  const resource = useAttachmentResource(id);
  return (
    <div data-slot="aui_user-message-file" className="py-1">
      {resource?.url && resource.view?.mimeType.startsWith("image/") ? (
        <Image
          type="image"
          image={resource.url}
          filename={resource.view.filename}
          status={{ type: "complete" }}
        />
      ) : (
        <File.Root>
          <File.Icon mimeType={resource?.view?.mimeType} />
          <File.Name>
            {resource?.view?.filename ?? filename ?? "附件"}
          </File.Name>
          {resource?.view && <File.Size bytes={resource.view.sizeBytes} />}
          {resource?.view && (
            <File.Download
              data={resource.url ?? "blob:pending"}
              sourceType="url"
              mimeType={resource.view.mimeType}
              filename={resource.view.filename}
              aria-label={`下载 ${resource.view.filename}`}
              onClick={async (event) => {
                const anchor = event.currentTarget;
                if (anchor.href !== "blob:pending") return;
                event.preventDefault();
                const url = await resource.download?.();
                if (url && anchor.isConnected) {
                  anchor.href = url;
                  anchor.click();
                }
              }}
            />
          )}
        </File.Root>
      )}
      {(!resource?.view || resource.failed) && (
        <span role="status" className="text-muted-foreground text-xs">
          {resource?.failed ? "附件暂不可用，请重试下载。" : "正在读取附件…"}
        </span>
      )}
    </div>
  );
};

const UserFilePart: FileMessagePartComponent = (part) =>
  part.sourceType === "id" && /^[0-9a-f-]{36}$/i.test(part.data) ? (
    <AuthenticatedUserFilePart id={part.data} filename={part.filename} />
  ) : (
    <div data-slot="aui_user-message-file" className="py-1">
      <File {...part} />
    </div>
  );

const UserImagePart: ImageMessagePartComponent = (part) => (
  <div data-slot="aui_user-message-image" className="py-1">
    <Image {...part} />
  </div>
);

export const UserMessage: FC = () => {
  const readOnly = useThreadReadOnly();
  return (
    <MessagePrimitive.Root
      data-slot="aui_user-message-root"
      className="group/user-message fade-in slide-in-from-bottom-1 animate-in grid auto-rows-auto grid-cols-[minmax(72px,1fr)_auto] content-start gap-y-2 px-2 duration-150 [contain-intrinsic-size:auto_200px] [content-visibility:auto] [&:where(>*)]:col-start-2"
      data-role="user"
    >
      <UserMessageAttachments />

      <div className="aui-user-message-content-wrapper relative col-start-2 min-w-0 pb-6">
        <div className="aui-user-message-content whitespace-pre-wrap peer bg-muted text-foreground rounded-xl px-4 py-2 text-sm leading-relaxed wrap-break-word empty:hidden">
          <MessagePrimitive.Parts
            components={{
              Text: UserDirectiveText,
              File: UserFilePart,
              Image: UserImagePart,
            }}
          />
        </div>
        <div className="aui-user-action-bar-wrapper absolute end-0 bottom-0 peer-empty:hidden pointer-events-none opacity-0 transition-opacity duration-150 group-hover/user-message:pointer-events-auto group-hover/user-message:opacity-100 group-focus-within/user-message:pointer-events-auto group-focus-within/user-message:opacity-100">
          {!readOnly && <UserActionBar />}
        </div>
      </div>
    </MessagePrimitive.Root>
  );
};

const UserActionBar: FC = () => {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      className="aui-user-action-bar-root flex items-center gap-1"
    >
      <ActionBarPrimitive.Edit
        render={
          <TooltipIconButton tooltip="编辑" className="aui-user-action-edit" />
        }
      >
        <PencilIcon />
      </ActionBarPrimitive.Edit>
      <CopyMessageAction />
    </ActionBarPrimitive.Root>
  );
};

const EditComposer: FC<EditComposerOptions> = ({
  sendDisabledReason,
  modelSelection,
  webAccess,
  ...references
}) => {
  const aui = useAui();
  const captureAttachmentInput = useCaptureAttachmentInput();
  const model = modelSelection?.selection.model;
  const reasoningEffort = modelSelection?.selection.reasoningEffort;
  const webEnabled = webAccess?.enabled;
  useLayoutEffect(() => {
    if (model === undefined && webEnabled === undefined) return;
    aui
      .message()
      .composer()
      .setRunConfig(
        createComposerRunConfig({
          model,
          reasoning_effort: reasoningEffort,
          web_access_enabled: webEnabled ?? false,
          user_time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        }),
      );
  }, [aui, model, reasoningEffort, webEnabled]);
  return (
    <MessagePrimitive.Root
      data-slot="aui_edit-composer-wrapper"
      className="flex flex-col px-2 [contain-intrinsic-size:auto_200px] [content-visibility:auto]"
    >
      <div
        className="relative ms-auto w-full max-w-[85%]"
        data-slot="aui-edit-composer-shell"
      >
        <ComposerPrimitive.Unstable_TriggerPopoverRoot>
          <ReferenceTriggers {...references} />
          <ComposerPrimitive.Root
            onSubmit={(event) => {
              if (sendDisabledReason) event.preventDefault();
            }}
            className="aui-edit-composer-root border-border/60 dark:border-muted-foreground/15 flex w-full cursor-text flex-col rounded-(--composer-radius) border bg-(--composer-bg)"
          >
            <ComposerPrimitive.AttachmentDropzone
              className="flex w-full flex-col gap-2"
              onDropCapture={captureAttachmentInput}
              onPasteCapture={(event) => {
                const files = Array.from(event.clipboardData.files);
                if (!files.length) return;
                captureAttachmentInput?.();
                const composer = aui.message().composer();
                for (const file of files)
                  void composer.addAttachment(file).catch(() => {});
                if (!event.clipboardData.getData("text/plain"))
                  event.preventDefault();
              }}
            >
              <ComposerAttachments />
              <LexicalComposerInput
                className={LEXICAL_INPUT_CLASS}
                directiveChip={ReferenceChip}
                aria-label="编辑消息"
                submitMode={sendDisabledReason ? "none" : "enter"}
                autoFocus
              />
            </ComposerPrimitive.AttachmentDropzone>
            <div className="aui-edit-composer-footer mx-2.5 mb-2.5 flex items-center gap-1.5 self-end">
              <ComposerAddMenu webAccess={webAccess} />
              <ComposerPrimitive.Cancel
                render={
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-8 rounded-full px-3.5"
                  />
                }
              >
                取消
              </ComposerPrimitive.Cancel>
              <ComposerPrimitive.Send
                disabled={Boolean(sendDisabledReason)}
                render={
                  <Button size="sm" className="h-8 rounded-full px-3.5" />
                }
              >
                发送
              </ComposerPrimitive.Send>
            </div>
          </ComposerPrimitive.Root>
        </ComposerPrimitive.Unstable_TriggerPopoverRoot>
      </div>
    </MessagePrimitive.Root>
  );
};
