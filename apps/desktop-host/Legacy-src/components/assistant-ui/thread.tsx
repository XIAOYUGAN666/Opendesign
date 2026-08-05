import {
  ComposerAddAttachment,
  ComposerAttachments,
  UserMessageAttachments,
} from "@/components/assistant-ui/attachment";
import {
  Reasoning,
  ReasoningContent,
  ReasoningRoot,
  ReasoningText,
  ReasoningTrigger,
} from "@/components/assistant-ui/reasoning";
import { DotMatrix } from "@/components/assistant-ui/dot-matrix";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";
import {
  ToolGroupContent,
  ToolGroupRoot,
  ToolGroupTrigger,
} from "@/components/assistant-ui/tool-group";
import { StreamdownText } from "@/components/assistant-ui/streamdown-text";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useApprovalRuntime } from "@/assistant/approval/ApprovalRuntimeProvider";
import { ThreadRuntimeStatus } from "@/assistant/ThreadRuntimeStatus";
import {
  ActionBarPrimitive,
  AuiIf,
  type AssistantState,
  BranchPickerPrimitive,
  ComposerPrimitive,
  ErrorPrimitive,
  groupPartByType,
  MessagePrimitive,
  SuggestionPrimitive,
  ThreadPrimitive,
  type ToolCallMessagePartComponent,
  useAui,
  useAuiState,
} from "@assistant-ui/react";
import { useLangChainStream } from "@assistant-ui/react-langchain";
import {
  ArrowDownIcon,
  ArrowUpIcon,
  CheckIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  ClipboardIcon,
  DownloadIcon,
  MicIcon,
  PencilIcon,
  RefreshCwIcon,
  SquareIcon,
} from "lucide-react";
import {
  createContext,
  type ComponentType,
  type FC,
  type PropsWithChildren,
  type ReactNode,
  type SyntheticEvent,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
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
  ToolFallback?: ToolCallMessagePartComponent | undefined;
  ToolGroup?:
    | ComponentType<PropsWithChildren<{ group: ThreadGroupPart }>>
    | undefined;
  ReasoningGroup?:
    | ComponentType<PropsWithChildren<{ group: ThreadGroupPart }>>
    | undefined;
};

export type ThreadProps = {
  components?: ThreadComponents | undefined;
  approvalDock?: ReactNode;
  composerModelSelector?: ReactNode;
  composerToolbar?: ReactNode;
};

const EMPTY_COMPONENTS: ThreadComponents = {};

const ThreadComponentsContext =
  createContext<ThreadComponents>(EMPTY_COMPONENTS);

// Startup exposes a loading placeholder thread; treat it as a new chat so
// the composer mounts centered. Loads after startup keep the docked layout.
const isNewChatView = (s: AssistantState) =>
  s.thread.messages.length === 0 &&
  (!s.thread.isLoading || s.threads.isLoading);

type PendingFirstSend = {
  localId: string;
  serverId?: string;
};

function firstSendError(error: unknown): string {
  return error instanceof Error && error.message
    ? error.message
    : "无法创建任务，请重试。";
}

function useFirstSendGate() {
  const aui = useAui();
  const localId = useAuiState((state) => state.threadListItem.id);
  const status = useAuiState((state) => state.threadListItem.status);
  const streamThreadId = useLangChainStream()?.threadId;
  const inFlight = useRef<PendingFirstSend | undefined>(undefined);
  const [pending, setPending] = useState<PendingFirstSend>();
  const [error, setError] = useState<string>();

  const intercept = useCallback(
    (event: SyntheticEvent) => {
      if (status !== "new" && inFlight.current === undefined) return;

      event.preventDefault();
      if (inFlight.current !== undefined) return;

      const request = { localId };
      inFlight.current = request;
      setPending(request);
      setError(undefined);

      void aui
        .threadListItem()
        .initialize()
        .then(({ remoteId, externalId }) => {
          const ready = { localId, serverId: externalId ?? remoteId };
          inFlight.current = ready;
          setPending(ready);
        })
        .catch((reason: unknown) => {
          inFlight.current = undefined;
          setPending(undefined);
          setError(firstSendError(reason));
        });
    },
    [aui, localId, status],
  );

  useEffect(() => {
    if (pending?.serverId === undefined) return;
    if (pending.localId !== localId) {
      inFlight.current = undefined;
      setPending(undefined);
      return;
    }
    if (streamThreadId !== pending.serverId) return;

    aui.composer().send();
    inFlight.current = undefined;
    setPending(undefined);
  }, [aui, localId, pending, streamThreadId]);

  useEffect(() => {
    setError(undefined);
  }, [localId]);

  return { error, intercept };
}

export const Thread: FC<ThreadProps> = ({
  components = EMPTY_COMPONENTS,
  approvalDock,
  composerModelSelector,
  composerToolbar,
}) => {
  const isEmpty = useAuiState(isNewChatView);

  return (
    <ThreadComponentsContext.Provider value={components}>
      <ThreadRoot
        isEmpty={isEmpty}
        approvalDock={approvalDock}
        composerModelSelector={composerModelSelector}
        composerToolbar={composerToolbar}
      />
    </ThreadComponentsContext.Provider>
  );
};

const ThreadRoot: FC<{
  isEmpty: boolean;
  approvalDock?: ReactNode;
  composerModelSelector?: ReactNode;
  composerToolbar?: ReactNode;
}> = ({ isEmpty, approvalDock, composerModelSelector, composerToolbar }) => {
  const { Welcome = ThreadWelcome } = useContext(ThreadComponentsContext);

  return (
    <ThreadPrimitive.Root
      className="aui-root aui-thread-root bg-background @container flex h-full min-w-0 flex-col"
      style={{
        ["--thread-max-width" as string]: "44rem",
        ["--composer-bg" as string]:
          "color-mix(in oklab, var(--color-muted) 30%, var(--color-background))",
        ["--composer-radius" as string]: "1.5rem",
        ["--composer-padding" as string]: "8px",
      }}
    >
      <ThreadPrimitive.Viewport
        turnAnchor="top"
        data-slot="aui_thread-viewport"
        className="relative flex min-w-0 flex-1 flex-col overflow-x-hidden overflow-y-scroll scroll-smooth"
      >
        <div
          className={cn(
            "mx-auto flex w-full max-w-(--thread-max-width) flex-1 flex-col px-4 pt-4",
            isEmpty && "justify-center",
          )}
        >
          <ThreadRuntimeStatus />
          <AuiIf condition={isNewChatView}>
            <Welcome />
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
            <ThreadScrollToBottom />
            {approvalDock}
            <Composer
              modelSelector={composerModelSelector}
              toolbar={composerToolbar}
            />
            <AuiIf condition={(s) => isNewChatView(s) && s.composer.isEmpty}>
              <ThreadSuggestions />
            </AuiIf>
          </ThreadPrimitive.ViewportFooter>
        </div>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
};

const ThreadMessage: FC = () => {
  const { AssistantMessage: AssistantMessageComponent = AssistantMessage } =
    useContext(ThreadComponentsContext);
  const role = useAuiState((s) => s.message.role);
  const isEditing = useAuiState((s) => s.message.composer.isEditing);

  if (isEditing) return <EditComposer />;
  if (role === "user") return <UserMessage />;
  return <AssistantMessageComponent />;
};

const ThreadScrollToBottom: FC = () => {
  return (
    <ThreadPrimitive.ScrollToBottom render={<TooltipIconButton tooltip="滚动到底部" variant="outline" className="aui-thread-scroll-to-bottom dark:border-border dark:bg-background dark:hover:bg-accent absolute -top-12 z-10 self-center rounded-full p-4 disabled:invisible" />}><ArrowDownIcon /></ThreadPrimitive.ScrollToBottom>
  );
};

const ThreadWelcome: FC = () => {
  return (
    <div className="aui-thread-welcome-root mb-6 flex flex-col items-center px-4 text-center">
      <h1 className="aui-thread-welcome-message-inner fade-in slide-in-from-bottom-1 animate-in fill-mode-both text-2xl font-semibold duration-200">
        今天要处理什么？
      </h1>
    </div>
  );
};

const ThreadSuggestions: FC = () => {
  return (
    <div className="aui-thread-welcome-suggestions flex w-full flex-wrap items-center justify-center gap-2 px-4">
      <ThreadPrimitive.Suggestions>
        {() => <ThreadSuggestionItem />}
      </ThreadPrimitive.Suggestions>
    </div>
  );
};

const ThreadSuggestionItem: FC = () => {
  return (
    <div className="aui-thread-welcome-suggestion-display fade-in slide-in-from-bottom-2 animate-in fill-mode-both duration-200">
      <SuggestionPrimitive.Trigger send render={<Button variant="ghost" className="aui-thread-welcome-suggestion text-foreground hover:bg-muted border-border/60 h-auto gap-1.5 rounded-full border px-3.5 py-1.5 text-sm font-normal whitespace-nowrap transition-colors" />}><SuggestionPrimitive.Title className="aui-thread-welcome-suggestion-text-1" /><SuggestionPrimitive.Description className="aui-thread-welcome-suggestion-text-2 empty:hidden" /></SuggestionPrimitive.Trigger>
    </div>
  );
};

const Composer: FC<{
  modelSelector?: ReactNode;
  toolbar?: ReactNode;
}> = ({ modelSelector, toolbar }) => {
  const { error, intercept } = useFirstSendGate();

  return (
    <ComposerPrimitive.Root
      onSubmit={intercept}
      className="aui-composer-root relative flex w-full flex-col"
    >
      <ComposerPrimitive.AttachmentDropzone render={<div data-slot="aui_composer-shell" className="border-border/60 data-[dragging=true]:border-ring focus-within:border-border dark:border-muted-foreground/15 dark:focus-within:border-muted-foreground/30 flex w-full flex-col gap-2 rounded-(--composer-radius) border bg-(--composer-bg) p-(--composer-padding) shadow-[0_4px_16px_-8px_rgba(0,0,0,0.08),0_1px_2px_rgba(0,0,0,0.04)] transition-[border-color,box-shadow] focus-within:shadow-[0_6px_24px_-8px_rgba(0,0,0,0.12),0_1px_2px_rgba(0,0,0,0.05)] data-[dragging=true]:border-dashed data-[dragging=true]:bg-[color-mix(in_oklab,var(--color-accent)_50%,var(--color-background))] dark:shadow-none" />}><ComposerAttachments /><ComposerPrimitive.Input
                      placeholder="输入消息..."
                      className="aui-composer-input placeholder:text-muted-foreground/80 max-h-32 min-h-10 w-full resize-none bg-transparent px-2.5 py-1 text-base outline-none"
                      rows={1}
                      autoFocus
                      aria-label="消息输入"
                    /><ComposerAction modelSelector={modelSelector} toolbar={toolbar} onSend={intercept} /></ComposerPrimitive.AttachmentDropzone>
      {error ? (
        <p role="alert" className="mt-2 px-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}
    </ComposerPrimitive.Root>
  );
};

export const ComposerActionRow: FC<{
  start: ReactNode;
  end: ReactNode;
}> = ({ start, end }) => {
  return (
    <div
      data-testid="composer-action-row"
      data-slot="aui_composer-action-row"
      className="aui-composer-action-wrapper relative flex min-w-0 flex-wrap items-center justify-between gap-2"
    >
      <div
        data-testid="composer-action-start"
        data-slot="aui_composer-action-start"
        className="flex min-w-0 max-w-full items-center gap-1.5"
      >
        {start}
      </div>
      <div
        data-slot="aui_composer-action-end"
        className="flex min-w-0 max-w-full items-center gap-1.5"
      >
        {end}
      </div>
    </div>
  );
};

const ComposerAction: FC<{
  modelSelector?: ReactNode;
  toolbar?: ReactNode;
  onSend: (event: SyntheticEvent) => void;
}> = ({ modelSelector, toolbar, onSend }) => {
  const { controlsLocked } = useApprovalRuntime();

  return (
    <ComposerActionRow
      start={
        <>
          <ComposerAddAttachment disabled={controlsLocked} />
          {toolbar ? (
            <div className="min-w-0 overflow-hidden">{toolbar}</div>
          ) : null}
        </>
      }
      end={
        <>
          {modelSelector ? (
            <div className="min-w-0">{modelSelector}</div>
          ) : null}
          <AuiIf condition={(s) => s.thread.capabilities.dictation}>
            <AuiIf condition={(s) => s.composer.dictation == null}>
              <ComposerPrimitive.Dictate disabled={controlsLocked} render={<TooltipIconButton tooltip="语音输入" side="bottom" type="button" variant="ghost" size="icon" className="aui-composer-dictate size-7 rounded-full" aria-label="开始语音输入" disabled={controlsLocked} />}><MicIcon className="aui-composer-dictate-icon size-4" /></ComposerPrimitive.Dictate>
            </AuiIf>
            <AuiIf condition={(s) => s.composer.dictation != null}>
              <ComposerPrimitive.StopDictation render={<TooltipIconButton tooltip="停止语音" side="bottom" type="button" variant="ghost" size="icon" className="aui-composer-stop-dictation text-destructive size-7 rounded-full" aria-label="停止语音输入" />}><SquareIcon className="aui-composer-stop-dictation-icon size-3.5 animate-pulse fill-current" /></ComposerPrimitive.StopDictation>
            </AuiIf>
          </AuiIf>
          <AuiIf condition={(s) => !s.thread.isRunning && !controlsLocked}>
            <ComposerPrimitive.Send onClick={onSend} render={<TooltipIconButton tooltip="发送" side="bottom" type="button" variant="default" size="icon" className="aui-composer-send size-7 rounded-full" aria-label="发送" />}><ArrowUpIcon className="aui-composer-send-icon size-4.5" /></ComposerPrimitive.Send>
          </AuiIf>
          <AuiIf condition={(s) => s.thread.isRunning}>
            <ComposerPrimitive.Cancel render={<Button type="button" variant="default" size="icon" className="aui-composer-cancel size-7 rounded-full" aria-label="停止生成" />}><SquareIcon className="aui-composer-cancel-icon size-3.5 fill-current" /></ComposerPrimitive.Cancel>
          </AuiIf>
        </>
      }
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

export const AssistantMessageIndicator: FC = () => {
  return (
    <DotMatrix
      state="loading"
      label="助手正在处理"
      className="aui-assistant-message-indicator text-muted-foreground"
    />
  );
};

const MESSAGE_ACTION_BAR_CLASS =
  "text-muted-foreground inline-flex items-center gap-1 duration-200 " +
  "motion-safe:data-[floating]:animate-in motion-safe:data-[floating]:fade-in " +
  "motion-safe:data-[floating]:slide-in-from-bottom-1 " +
  "motion-reduce:data-[floating]:animate-none " +
  "data-[floating]:-ms-0.5 data-[floating]:rounded-lg " +
  "data-[floating]:border data-[floating]:border-border/60 " +
  "data-[floating]:bg-background/95 data-[floating]:p-0.5 " +
  "data-[floating]:shadow-sm data-[floating]:backdrop-blur-sm";

const MESSAGE_ACTION_BUTTON_CLASS = "size-7 p-1.5";
const MESSAGE_ACTION_ICON_CLASS = "size-4";

const AssistantMessage: FC = () => {
  const {
    ToolFallback: ToolFallbackComponent = ToolFallback,
    ToolGroup,
    ReasoningGroup,
  } = useContext(ThreadComponentsContext);

  // reserves space for action bar and compensates with `-mb` for consistent msg spacing
  // keeps hovered action bar from shifting layout (autohide doesn't support absolute positioning well)
  // for pt-[n] use -mb-[n + 6] & min-h-[n + 6] to preserve compensation
  const ACTION_BAR_PT = "pt-1.5";
  const ACTION_BAR_HEIGHT = `-mb-7.5 min-h-7.5 ${ACTION_BAR_PT}`;

  return (
    <MessagePrimitive.Root
      data-slot="aui_assistant-message-root"
      data-role="assistant"
      className="fade-in slide-in-from-bottom-1 animate-in relative duration-150"
    >
      <div
        data-slot="aui_assistant-message-content"
        // [contain-intrinsic-size:auto_24px] fixes issue #4104, don't change without checking for regressions
        className="text-foreground px-2 leading-relaxed wrap-break-word [contain-intrinsic-size:auto_24px] [content-visibility:auto]"
      >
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
                if (ReasoningGroup) {
                  return (
                    <ReasoningGroup group={part}>{children}</ReasoningGroup>
                  );
                }
                const running = part.status.type === "running";
                return (
                  <ReasoningRoot variant="ghost" streaming={running}>
                    <ReasoningTrigger active={running} />
                    <ReasoningContent aria-busy={running}>
                      <ReasoningText>{children}</ReasoningText>
                    </ReasoningContent>
                  </ReasoningRoot>
                );
              }
              case "text":
                return <StreamdownText />;
              case "reasoning":
                return <Reasoning {...part} />;
              case "tool-call":
                return part.toolUI ?? <ToolFallbackComponent {...part} />;
              case "data":
                return part.dataRendererUI;
              case "indicator":
                return <AssistantMessageIndicator />;
              default:
                return null;
            }
          }}
        </MessagePrimitive.GroupedParts>
        <MessageError />
      </div>

      <div
        data-slot="aui_assistant-message-footer"
        className={cn("ms-2 flex items-center", ACTION_BAR_HEIGHT)}
      >
        <div
          data-slot="aui_assistant-action-bar-slot"
          className="w-24 shrink-0"
        >
          <AssistantActionBar />
        </div>
        <BranchPicker />
      </div>
    </MessagePrimitive.Root>
  );
};

const AssistantActionBar: FC = () => {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      autohide="not-last"
      autohideFloat="always"
      className={cn(
        "aui-assistant-action-bar-root",
        MESSAGE_ACTION_BAR_CLASS,
      )}
    >
      <ActionBarPrimitive.Copy
        copiedDuration={2000}
        render={
          <TooltipIconButton
            tooltip="复制"
            className={MESSAGE_ACTION_BUTTON_CLASS}
          />
        }
      >
        <AuiIf condition={(s) => s.message.isCopied}>
          <CheckIcon
            className={cn(
              MESSAGE_ACTION_ICON_CLASS,
              "animate-in zoom-in-50 fade-in duration-200 ease-out",
            )}
          />
        </AuiIf>
        <AuiIf condition={(s) => !s.message.isCopied}>
          <ClipboardIcon
            className={cn(
              MESSAGE_ACTION_ICON_CLASS,
              "animate-in zoom-in-75 fade-in duration-150",
            )}
          />
        </AuiIf>
      </ActionBarPrimitive.Copy>
      <ActionBarPrimitive.Reload
        render={
          <TooltipIconButton
            tooltip="重新生成"
            className={MESSAGE_ACTION_BUTTON_CLASS}
          />
        }
      >
        <RefreshCwIcon className={MESSAGE_ACTION_ICON_CLASS} />
      </ActionBarPrimitive.Reload>
      <ActionBarPrimitive.ExportMarkdown
        render={
          <TooltipIconButton
            tooltip="导出 Markdown"
            className={MESSAGE_ACTION_BUTTON_CLASS}
          />
        }
      >
        <DownloadIcon className={MESSAGE_ACTION_ICON_CLASS} />
      </ActionBarPrimitive.ExportMarkdown>
    </ActionBarPrimitive.Root>
  );
};

const UserMessage: FC = () => {
  return (
    <MessagePrimitive.Root
      data-slot="aui_user-message-root"
      className="fade-in slide-in-from-bottom-1 animate-in grid auto-rows-auto grid-cols-[minmax(72px,1fr)_auto] content-start gap-y-2 px-2 duration-150 [contain-intrinsic-size:auto_60px] [content-visibility:auto] [&:where(>*)]:col-start-2"
      data-role="user"
    >
      <UserMessageAttachments />

      <div className="aui-user-message-content-wrapper relative col-start-2 min-w-0">
        <div className="aui-user-message-content bg-muted text-foreground rounded-xl px-4 py-2 wrap-break-word empty:hidden">
          <MessagePrimitive.Parts />
        </div>
      </div>

      <div
        data-slot="aui_user-message-footer"
        className="col-span-full col-start-1 row-start-3 -me-1 flex min-h-[34px] items-center justify-end"
      >
        <div
          data-slot="aui_user-action-bar-slot"
          className="w-16 shrink-0"
        >
          <UserActionBar />
        </div>
        <BranchPicker
          data-slot="aui_user-branch-picker"
          className="justify-end"
        />
      </div>
    </MessagePrimitive.Root>
  );
};

const UserActionBar: FC = () => {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      autohide="not-last"
      autohideFloat="always"
      className={cn("aui-user-action-bar-root", MESSAGE_ACTION_BAR_CLASS)}
    >
      <ActionBarPrimitive.Copy
        copiedDuration={2000}
        render={
          <TooltipIconButton
            tooltip="复制"
            className={MESSAGE_ACTION_BUTTON_CLASS}
          />
        }
      >
        <AuiIf condition={(s) => s.message.isCopied}>
          <CheckIcon
            className={cn(
              MESSAGE_ACTION_ICON_CLASS,
              "animate-in zoom-in-50 fade-in duration-200 ease-out",
            )}
          />
        </AuiIf>
        <AuiIf condition={(s) => !s.message.isCopied}>
          <ClipboardIcon
            className={cn(
              MESSAGE_ACTION_ICON_CLASS,
              "animate-in zoom-in-75 fade-in duration-150",
            )}
          />
        </AuiIf>
      </ActionBarPrimitive.Copy>
      <ActionBarPrimitive.Edit
        render={
          <TooltipIconButton
            tooltip="编辑"
            className={cn("aui-user-action-edit", MESSAGE_ACTION_BUTTON_CLASS)}
          />
        }
      >
        <PencilIcon className={MESSAGE_ACTION_ICON_CLASS} />
      </ActionBarPrimitive.Edit>
    </ActionBarPrimitive.Root>
  );
};

const EditComposer: FC = () => {
  return (
    <MessagePrimitive.Root
      data-slot="aui_edit-composer-wrapper"
      className="flex flex-col px-2"
    >
      <ComposerPrimitive.Root className="aui-edit-composer-root border-border/60 dark:border-muted-foreground/15 ms-auto flex w-full max-w-[85%] flex-col rounded-(--composer-radius) border bg-(--composer-bg) shadow-[0_4px_16px_-8px_rgba(0,0,0,0.08),0_1px_2px_rgba(0,0,0,0.04)] dark:shadow-none">
        <ComposerPrimitive.Input
          className="aui-edit-composer-input text-foreground min-h-14 w-full resize-none bg-transparent px-4 pt-3 pb-1 text-base outline-none"
          autoFocus
        />
        <div className="aui-edit-composer-footer mx-2.5 mb-2.5 flex items-center gap-1.5 self-end">
          <ComposerPrimitive.Cancel render={<Button variant="ghost" size="sm" className="h-8 rounded-full px-3.5" />}>取消
                              </ComposerPrimitive.Cancel>
          <ComposerPrimitive.Send render={<Button size="sm" className="h-8 rounded-full px-3.5" />}>更新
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
      <BranchPickerPrimitive.Previous render={<TooltipIconButton tooltip="上一个" />}><ChevronLeftIcon /></BranchPickerPrimitive.Previous>
      <span className="aui-branch-picker-state font-medium">
        <BranchPickerPrimitive.Number /> / <BranchPickerPrimitive.Count />
      </span>
      <BranchPickerPrimitive.Next render={<TooltipIconButton tooltip="下一个" />}><ChevronRightIcon /></BranchPickerPrimitive.Next>
    </BranchPickerPrimitive.Root>
  );
};
