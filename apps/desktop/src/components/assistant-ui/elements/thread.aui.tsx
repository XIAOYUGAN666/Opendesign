"use client";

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
import { AssistantLoadingState } from "@/components/assistant-ui/elements/loading-state.aui";
import { StaticReasoningGroup } from "@/components/assistant-ui/elements/reasoning-panel.aui";
import { Reasoning } from "@/components/assistant-ui/elements/reasoning.aui";
import { StreamingTextPart } from "@/components/assistant-ui/elements/streaming-text.aui";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { TodoListPopover } from "@/components/assistant-ui/elements/todo-list";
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
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { ModelIcon } from "@lobehub/icons";
import {
  ActionBarMorePrimitive,
  ActionBarPrimitive,
  AuiIf,
  type AssistantState,
  BranchPickerPrimitive,
  ComposerPrimitive,
  ErrorPrimitive,
  groupPartByType,
  MessagePrimitive,
  ThreadPrimitive,
  type FileMessagePartComponent,
  type ImageMessagePartComponent,
  type TextMessagePartComponent,
  type ToolCallMessagePartComponent,
  useAuiState,
} from "@assistant-ui/react";
import {
  ArrowDownIcon,
  ArrowUpIcon,
  CheckIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  CopyIcon,
  DownloadIcon,
  MicIcon,
  MoreHorizontalIcon,
  PencilIcon,
  PlusIcon,
  RefreshCwIcon,
  SquareIcon,
} from "lucide-react";
import {
  createContext,
  Fragment,
  useContext,
  type ComponentType,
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
  AssistantMessage?: ComponentType | undefined;
  Welcome?: ComponentType | undefined;
  ComposerFooter?: ComponentType | undefined;
  ComposerActionBarLeading?: ComponentType | undefined;
  ViewportFooterInteraction?: ComponentType<PropsWithChildren> | undefined;
  ToolFallback?: ToolCallMessagePartComponent | undefined;
  ToolGroup?:
    | ComponentType<PropsWithChildren<{ group: ThreadGroupPart }>>
    | undefined;
};

export type ThreadProps = {
  components?: ThreadComponents | undefined;
  autoFocus?: boolean | undefined;
  modelSelection?: ComposerModelSelectionState | undefined;
  sendDisabledReason?: string | undefined;
};

type AgentModelId =
  | "deepseek:deepseek-v4-flash"
  | "deepseek:deepseek-v4-pro"
  | "openai:gpt-5.6-luna"
  | "openai:gpt-5.4-nano";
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
    id: "deepseek:deepseek-v4-flash",
    name: "DeepSeek V4 Flash",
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
    id: "openai:gpt-5.6-luna",
    name: "GPT-5.6 Luna",
    efforts: [
      { id: "low", name: "Low" },
      { id: "medium", name: "Med" },
      { id: "high", name: "High" },
      { id: "xhigh", name: "XHigh" },
    ],
    defaultEffort: "medium",
  },
  {
    id: "openai:gpt-5.4-nano",
    name: "GPT-5.4 Nano",
    efforts: [
      { id: "low", name: "Low" },
      { id: "medium", name: "Med" },
      { id: "high", name: "High" },
      { id: "xhigh", name: "XHigh" },
    ],
    defaultEffort: "medium",
  },
];

const EMPTY_COMPONENTS: ThreadComponents = {};

const ThreadComponentsContext =
  createContext<ThreadComponents>(EMPTY_COMPONENTS);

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
  modelSelection,
  sendDisabledReason,
}) => {
  const isEmpty = useAuiState((s) => s.thread.isEmpty);

  return (
    <ThreadComponentsContext.Provider value={components}>
      <ThreadRoot
        isEmpty={isEmpty}
        autoFocus={autoFocus}
        modelSelection={modelSelection}
        sendDisabledReason={sendDisabledReason}
      />
    </ThreadComponentsContext.Provider>
  );
};

const ThreadRoot: FC<{
  isEmpty: boolean;
  autoFocus: boolean;
  modelSelection?: ComposerModelSelectionState;
  sendDisabledReason?: string;
}> = ({
  isEmpty,
  autoFocus,
  modelSelection,
  sendDisabledReason,
}) => {
  const {
    Welcome = ThreadWelcome,
    ComposerFooter: ComposerFooterComponent,
    ComposerActionBarLeading,
    ViewportFooterInteraction = Fragment,
  } = useContext(ThreadComponentsContext);

  return (
    <ThreadPrimitive.Root
      className="aui-root aui-thread-root bg-background @container flex h-full flex-col"
      style={{
        ["--thread-min-width" as string]: "min(100%, 22rem)",
        ["--thread-max-width" as string]: "50rem",
        ["--composer-min-width" as string]: "min(100%, 20rem)",
        ["--composer-max-width" as string]: "48rem",
        ["--composer-bg" as string]: "var(--color-card)",
        ["--composer-radius" as string]: "1.5rem",
        ["--composer-padding" as string]: "8px",
      }}
    >
      <ThreadPrimitive.Viewport
        turnAnchor="top"
        data-slot="aui_thread-viewport"
        className="relative flex flex-1 flex-col overflow-x-auto overflow-y-scroll scroll-smooth"
      >
        <ConversationMapAui side="left" className="hidden @4xl:block" />
        <div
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
            <ThreadPrimitive.Messages>
              {() => <ThreadMessage />}
            </ThreadPrimitive.Messages>
          </div>

          <ThreadPrimitive.ViewportFooter
            className={cn(
              "aui-thread-viewport-footer bg-background flex flex-col gap-4 overflow-visible pb-4 md:pb-6",
              !isEmpty &&
                "sticky bottom-0 mt-auto rounded-t-(--composer-radius)",
            )}
          >
            <AuiIf condition={(s) => s.thread.isEmpty}>
              <EmptyState className="mx-auto w-full min-w-(--composer-min-width) max-w-(--composer-max-width)">
                <Welcome />
                <ViewportFooterInteraction>
                  <Composer
                  autoFocus={autoFocus}
                  modelSelection={modelSelection}
                  sendDisabledReason={sendDisabledReason}
                  actionBarLeading={ComposerActionBarLeading}
                  footer={ComposerFooterComponent}
                  />
                </ViewportFooterInteraction>
              </EmptyState>
            </AuiIf>
            <AuiIf condition={(s) => !s.thread.isEmpty}>
              <>
                <ThreadViewportControl />
                <ViewportFooterInteraction>
                <ThreadFollowupSuggestions />
                <Composer
                  autoFocus={autoFocus}
                  modelSelection={modelSelection}
                  sendDisabledReason={sendDisabledReason}
                  actionBarLeading={ComposerActionBarLeading}
                />
                </ViewportFooterInteraction>
              </>
            </AuiIf>
          </ThreadPrimitive.ViewportFooter>
        </div>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
};

const ThreadMessage: FC = () => {
  const { AssistantMessage: AssistantMessageComponent = DefaultAssistantMessage } =
    useContext(ThreadComponentsContext);
  const role = useAuiState((s) => s.message.role);
  const isEditing = useAuiState((s) => s.message.composer.isEditing);

  if (isEditing) return <EditComposer />;
  if (role === "user") return <UserMessage />;
  return <AssistantMessageComponent />;
};

const ThreadViewportControl: FC = () => {
  return (
    <div className="pointer-events-none absolute inset-x-0 -top-12 z-10 h-9">
      <div className="absolute inset-y-0 right-[calc(50%+1.5rem)] left-0 flex items-center justify-end [&>*]:pointer-events-auto">
        <TodoListPopover />
      </div>
      <div className="pointer-events-auto absolute left-1/2 -translate-x-1/2">
        <ThreadScrollToBottom />
      </div>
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
            className="aui-thread-typing-indicator bg-background border-border hover:bg-accent flex items-center justify-center rounded-full border shadow-sm transition-opacity disabled:invisible cursor-pointer px-3 py-1.5"
            aria-label="回到底部"
          />
        ) : (
          <TooltipIconButton
            tooltip="Scroll to bottom"
            variant="outline"
            className="aui-thread-scroll-to-bottom dark:border-border dark:bg-background dark:hover:bg-accent rounded-full p-4 disabled:invisible"
          />
        )
      }
    >
      {isRunning ? (
        <TypingIndicator className="aui-thread-typing-indicator" announce={false} />
      ) : (
        <ArrowDownIcon />
      )}
    </ThreadPrimitive.ScrollToBottom>
  );
};

const ThreadWelcome: FC = () => {
  return (
    <EmptyStateGreeting>今天我能帮你做什么？</EmptyStateGreeting>
  );
};

const Composer: FC<{
  autoFocus: boolean;
  modelSelection?: ComposerModelSelectionState;
  sendDisabledReason?: string;
  actionBarLeading?: ComponentType;
  footer?: ComponentType;
}> = ({
  autoFocus,
  modelSelection,
  sendDisabledReason,
  actionBarLeading,
  footer: Footer,
}) => {
  return (
    <div
      data-slot="aui-composer-shell"
      className="relative mx-auto w-full min-w-(--composer-min-width) max-w-(--composer-max-width)"
    >
      <ComposerPrimitive.Root
        className={cn(
          paper,
          "aui-composer-root relative z-10 flex w-full flex-col gap-0 rounded-[24px] p-2.5",
        )}
      >
        <ComposerPrimitive.AttachmentDropzone className="flex w-full flex-col gap-2">
          <AuiIf condition={(s) => s.thread.capabilities.attachments}>
            <ComposerAttachments />
          </AuiIf>
          <ComposerPrimitive.Input
            placeholder="请输入消息…"
            className="aui-composer-input placeholder:text-foreground/35 min-h-11 w-full resize-none overflow-y-auto bg-transparent px-3 text-[15px] outline-none"
            rows={1}
            maxRows={12}
            autoFocus={autoFocus}
            enterKeyHint="send"
            aria-label="消息输入框"
          />
          <ComposerAction
            modelSelection={modelSelection}
            sendDisabledReason={sendDisabledReason}
            actionBarLeading={actionBarLeading}
          />
        </ComposerPrimitive.AttachmentDropzone>
      </ComposerPrimitive.Root>
      {Footer ? <Footer /> : null}
    </div>
  );
};

const ComposerAction: FC<{
  modelSelection?: ComposerModelSelectionState;
  sendDisabledReason?: string;
  actionBarLeading?: ComponentType;
}> = ({ modelSelection, sendDisabledReason, actionBarLeading: ActionBarLeading }) => {
  return (
    <div className="aui-composer-action-wrapper relative flex min-w-0 items-center gap-2">
      <div
        data-slot="aui-composer-left-actions"
        className="flex min-w-0 items-center gap-1.5"
      >
        <div
          data-slot="aui-composer-attachment-slot"
          className="flex size-8 shrink-0 items-center justify-center"
        >
          <AuiIf condition={(s) => s.thread.capabilities.attachments}>
            <ComposerPrimitive.AddAttachment
              aria-label="添加附件"
              className={cn(
                ghostButton,
                "size-8 disabled:pointer-events-none disabled:opacity-30",
              )}
            >
              <PlusIcon className="size-4" />
            </ComposerPrimitive.AddAttachment>
          </AuiIf>
        </div>
        {ActionBarLeading ? <ActionBarLeading /> : null}
      </div>
      <div className="ml-auto flex shrink-0 items-center gap-1.5">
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
        <AuiIf condition={(s) => !s.thread.isRunning}>
          <ComposerPrimitive.Send
            aria-label="发送消息"
            aria-describedby={
              sendDisabledReason ? "composer-send-disabled-reason" : undefined
            }
            disabled={Boolean(sendDisabledReason)}
            className={cn(
              inkButton,
              "grid size-8 place-items-center rounded-full",
            )}
          >
            <ArrowUpIcon className="size-4" />
          </ComposerPrimitive.Send>
        </AuiIf>
        <AuiIf condition={(s) => s.thread.isRunning}>
          <ComposerPrimitive.Cancel
            aria-label="停止生成"
            className={cn(
              inkButton,
              "grid size-8 place-items-center rounded-full",
            )}
          >
            <SquareIcon className="size-3 fill-current" />
          </ComposerPrimitive.Cancel>
        </AuiIf>
      </div>
      {sendDisabledReason ? (
        <span
          id="composer-send-disabled-reason"
          className="sr-only"
        >
          {sendDisabledReason}
        </span>
      ) : null}
    </div>
  );
};

const ComposerModelSelector: FC<{
  modelSelection: ComposerModelSelectionState;
}> = ({ modelSelection }) => {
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
      variant="ghost"
      size="sm"
      align="end"
      side="top"
      className="h-8 max-w-[15.5rem] rounded-lg px-2 text-[13px]"
      contentClassName="w-72"
    />
  );
};

const MessageError: FC = () => {
  return (
    <MessagePrimitive.Error>
      <ErrorPrimitive.Root className="aui-message-error-root border-destructive bg-destructive/10 text-destructive dark:bg-destructive/5 mt-2 rounded-md border p-3 text-sm dark:text-red-200">
        <ErrorPrimitive.Message className="aui-message-error-message line-clamp-2" />
      </ErrorPrimitive.Root>
    </MessagePrimitive.Error>
  );
};

export function AssistantMessageShell({
  children,
  afterContent,
}: PropsWithChildren<{ afterContent?: ReactNode }>) {
  const ACTION_BAR_PT = "pt-1.5";
  const ACTION_BAR_HEIGHT = `min-h-7.5 ${ACTION_BAR_PT}`;
  return (
    <MessagePrimitive.Root
      data-slot="aui_assistant-message-root"
      data-role="assistant"
      className="fade-in slide-in-from-bottom-1 animate-in relative -mb-7.5 pb-7.5 duration-150 [contain-intrinsic-size:auto_200px] [content-visibility:auto]"
    >
      <div
        data-slot="aui_assistant-message-content"
        className="text-foreground px-2 leading-relaxed wrap-break-word"
      >
        {children}
        <MessageError />
      </div>
      {afterContent}
      <div
        data-slot="aui_assistant-message-footer"
        className={cn("ms-2 flex items-center", ACTION_BAR_HEIGHT)}
      >
        <BranchPicker />
        <AssistantActionBar />
      </div>
    </MessagePrimitive.Root>
  );
}

export const DefaultAssistantMessage: FC<{
  Text?: TextMessagePartComponent;
}> = ({ Text = StreamingTextPart }) => {
  const {
    ToolFallback: ToolFallbackComponent = ToolFallback,
    ToolGroup,
  } = useContext(ThreadComponentsContext);

  return (
    <AssistantMessageShell>
        <MessagePrimitive.GroupedParts
          groupBy={groupPartByType({
            reasoning: ["group-chainOfThought", "group-reasoning"],
            "tool-call": ["group-chainOfThought", "group-tool"],
            "standalone-tool-call": [],
          })}
        >
          {({ part, children }) => {
            switch (part.type) {
              case "group-chainOfThought":
                return <div data-slot="aui_chain-of-thought">{children}</div>;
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
                return <StaticReasoningGroup group={part} />;
              }
              case "text":
                return <Text {...part} />;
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
                return <AssistantLoadingState announce={false} />;
              default:
                return null;
            }
          }}
        </MessagePrimitive.GroupedParts>
    </AssistantMessageShell>
  );
};

const AssistantActionBar: FC = () => {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      autohide="not-last"
      className="aui-assistant-action-bar-root text-muted-foreground animate-in fade-in col-start-3 row-start-2 -ms-1 flex gap-1 duration-200"
    >
      <ActionBarPrimitive.Copy render={<TooltipIconButton tooltip="Copy" />}><AuiIf condition={(s) => s.message.isCopied}>
                      <CheckIcon className="animate-in zoom-in-50 fade-in duration-200 ease-out" />
                    </AuiIf><AuiIf condition={(s) => !s.message.isCopied}>
                      <CopyIcon className="animate-in zoom-in-75 fade-in duration-150" />
                    </AuiIf></ActionBarPrimitive.Copy>
      <ActionBarPrimitive.Reload render={<TooltipIconButton tooltip="Refresh" />}><RefreshCwIcon /></ActionBarPrimitive.Reload>
      <ActionBarMorePrimitive.Root>
        <ActionBarMorePrimitive.Trigger render={<TooltipIconButton tooltip="More" className="data-[state=open]:bg-accent" />}><MoreHorizontalIcon /></ActionBarMorePrimitive.Trigger>
        <ActionBarMorePrimitive.Content
          side="bottom"
          align="start"
          sideOffset={6}
          className="aui-action-bar-more-content bg-popover text-popover-foreground data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95 data-[state=open]:animate-in data-[state=closed]:fade-out-0 data-[state=closed]:zoom-out-95 data-[state=closed]:animate-out data-[side=bottom]:slide-in-from-top-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2 z-50 min-w-[8rem] overflow-hidden rounded-xl border p-1.5"
        >
          <ActionBarPrimitive.ExportMarkdown render={<ActionBarMorePrimitive.Item className="aui-action-bar-more-item hover:bg-accent hover:text-accent-foreground focus:bg-accent focus:text-accent-foreground flex cursor-pointer items-center gap-2 rounded-lg px-2.5 py-1.5 text-sm outline-none select-none" />}><DownloadIcon className="size-4" />Export as Markdown
                              </ActionBarPrimitive.ExportMarkdown>
        </ActionBarMorePrimitive.Content>
      </ActionBarMorePrimitive.Root>
    </ActionBarPrimitive.Root>
  );
};

const UserFilePart: FileMessagePartComponent = (part) => (
  <div data-slot="aui_user-message-file" className="py-1">
    <File {...part} />
  </div>
);

const UserImagePart: ImageMessagePartComponent = (part) => (
  <div data-slot="aui_user-message-image" className="py-1">
    <Image {...part} />
  </div>
);

const UserMessage: FC = () => {
  return (
    <MessagePrimitive.Root
      data-slot="aui_user-message-root"
      className="fade-in slide-in-from-bottom-1 animate-in grid auto-rows-auto grid-cols-[minmax(72px,1fr)_auto] content-start gap-y-2 px-2 duration-150 [contain-intrinsic-size:auto_200px] [content-visibility:auto] [&:where(>*)]:col-start-2"
      data-role="user"
    >
      <UserMessageAttachments />

      <div className="aui-user-message-content-wrapper relative col-start-2 min-w-0">
        <div className="aui-user-message-content peer bg-muted text-foreground rounded-xl px-4 py-2 wrap-break-word empty:hidden">
          <MessagePrimitive.Parts
            components={{ File: UserFilePart, Image: UserImagePart }}
          />
        </div>
        <div className="aui-user-action-bar-wrapper absolute start-0 top-1/2 -translate-x-full -translate-y-1/2 pe-2 peer-empty:hidden rtl:translate-x-full">
          <UserActionBar />
        </div>
      </div>

      <BranchPicker
        data-slot="aui_user-branch-picker"
        className="col-span-full col-start-1 row-start-3 -me-1 justify-end"
      />
    </MessagePrimitive.Root>
  );
};

const UserActionBar: FC = () => {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      autohide="not-last"
      className="aui-user-action-bar-root flex flex-col items-end"
    >
      <ActionBarPrimitive.Edit render={<TooltipIconButton tooltip="Edit" className="aui-user-action-edit" />}><PencilIcon /></ActionBarPrimitive.Edit>
    </ActionBarPrimitive.Root>
  );
};

const EditComposer: FC = () => {
  return (
    <MessagePrimitive.Root
      data-slot="aui_edit-composer-wrapper"
      className="flex flex-col px-2 [contain-intrinsic-size:auto_200px] [content-visibility:auto]"
    >
      <ComposerPrimitive.Root className="aui-edit-composer-root border-border/60 dark:border-muted-foreground/15 ms-auto flex w-full max-w-[85%] cursor-text flex-col rounded-(--composer-radius) border bg-(--composer-bg)">
        <ComposerPrimitive.Input
          className="aui-edit-composer-input text-foreground min-h-14 w-full resize-none bg-transparent px-4 pt-3 pb-1 text-base outline-none"
          autoFocus
        />
        <div className="aui-edit-composer-footer mx-2.5 mb-2.5 flex items-center gap-1.5 self-end">
          <ComposerPrimitive.Cancel render={<Button variant="ghost" size="sm" className="h-8 rounded-full px-3.5" />}>Cancel
                              </ComposerPrimitive.Cancel>
          <ComposerPrimitive.Send render={<Button size="sm" className="h-8 rounded-full px-3.5" />}>Update
                              </ComposerPrimitive.Send>
        </div>
      </ComposerPrimitive.Root>
    </MessagePrimitive.Root>
  );
};

const BranchPicker: FC<BranchPickerPrimitive.Root.Props> = ({
  className,
  ...rest
}) => {
  return (
    <BranchPickerPrimitive.Root
      hideWhenSingleBranch
      className={cn(
        "aui-branch-picker-root text-muted-foreground -ms-2 me-2 inline-flex items-center text-xs",
        className,
      )}
      {...rest}
    >
      <BranchPickerPrimitive.Previous render={<TooltipIconButton tooltip="Previous" />}><ChevronLeftIcon /></BranchPickerPrimitive.Previous>
      <span className="aui-branch-picker-state font-medium">
        <BranchPickerPrimitive.Number /> / <BranchPickerPrimitive.Count />
      </span>
      <BranchPickerPrimitive.Next render={<TooltipIconButton tooltip="Next" />}><ChevronRightIcon /></BranchPickerPrimitive.Next>
    </BranchPickerPrimitive.Root>
  );
};
