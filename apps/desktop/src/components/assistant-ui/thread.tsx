import {
  ActionBarPrimitive,
  AuiIf,
  ComposerPrimitive,
  groupPartByType,
  MessagePrimitive,
  ThreadPrimitive,
} from "@assistant-ui/react";
import {
  ArrowDownIcon,
  CheckIcon,
  CopyIcon,
  RefreshCwIcon,
  SendIcon,
  SquareIcon,
} from "lucide-react";

import {
  ComposerAddAttachment,
  ComposerAttachments,
  UserMessageAttachments,
} from "@/components/assistant-ui/attachment";
import { File } from "@/components/assistant-ui/file";
import { ThreadFollowupSuggestions } from "@/components/assistant-ui/follow-up-suggestions";
import { Image } from "@/components/assistant-ui/image";
import { MarkdownText } from "@/components/assistant-ui/markdown-text";
import { Reasoning, ReasoningContent, ReasoningRoot, ReasoningText, ReasoningTrigger } from "@/components/assistant-ui/reasoning";
import { ModelSelector } from "@/components/assistant-ui/model-selector";
import { Sources } from "@/components/assistant-ui/sources";
import { ToolFallback } from "@/components/assistant-ui/tool-fallback";
import { ToolGroupContent, ToolGroupRoot, ToolGroupTrigger } from "@/components/assistant-ui/tool-group";
import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

function UserMessage() {
  return (
    <MessagePrimitive.Root
      data-slot="aui_user-message-root"
      className="ml-auto max-w-[85%] flex flex-col gap-2 rounded-2xl bg-primary px-4 py-3 text-primary-foreground shadow-sm"
      data-role="user"
    >
      <UserMessageAttachments />
      <MessagePrimitive.Parts>
        {({ part }) => {
          if (part.type === "text") return <MarkdownText />;
          if (part.type === "image") return <Image {...part} />;
          if (part.type === "file") return <File {...part} />;
          return null;
        }}
      </MessagePrimitive.Parts>
    </MessagePrimitive.Root>
  );
}

function AssistantMessage() {
  return (
    <MessagePrimitive.Root
      data-slot="aui_assistant-message-root"
      className="group relative mr-auto max-w-[85%] rounded-2xl border bg-card px-4 py-3 text-card-foreground shadow-sm"
      data-role="assistant"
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
              return <MarkdownText />;
            case "image":
              return <Image {...part} />;
            case "file":
              return <File {...part} />;
            case "source":
              return <Sources {...part} />;
            case "reasoning":
              return <Reasoning {...part} />;
            case "tool-call":
              return part.toolUI ?? <ToolFallback {...part} />;
            default:
              return null;
          }
        }}
      </MessagePrimitive.GroupedParts>

      <ActionBarPrimitive.Root className="mt-2 flex items-center justify-end gap-1 opacity-0 transition-opacity group-hover:opacity-100">
        <ActionBarPrimitive.Copy asChild>
          <TooltipIconButton tooltip="复制内容">
            <AuiIf condition={(s) => s.message.isCopied}>
              <CheckIcon className="h-3.5 w-3.5 text-emerald-500" />
            </AuiIf>
            <AuiIf condition={(s) => !s.message.isCopied}>
              <CopyIcon className="h-3.5 w-3.5" />
            </AuiIf>
          </TooltipIconButton>
        </ActionBarPrimitive.Copy>
        <ActionBarPrimitive.Reload asChild>
          <TooltipIconButton tooltip="重新生成">
            <RefreshCwIcon className="h-3.5 w-3.5" />
          </TooltipIconButton>
        </ActionBarPrimitive.Reload>
      </ActionBarPrimitive.Root>
    </MessagePrimitive.Root>
  );
}

type ThreadProps = React.ComponentPropsWithoutRef<
  typeof ThreadPrimitive.Root
> & {
  readonly composer?: React.ReactNode;
  readonly showComposer?: boolean;
};

export function Thread({
  className,
  composer,
  showComposer = true,
  ...props
}: ThreadProps) {
  return (
    <ThreadPrimitive.Root
      className={cn("flex min-h-0 flex-col bg-background text-foreground", className)}
      {...props}
    >
      <ThreadPrimitive.Viewport className="thread-viewport min-h-0 flex-1 overflow-y-auto px-4 py-6">
        <ThreadPrimitive.Empty>
          <div className="grid min-h-full place-items-center text-center">
            <div className="flex max-w-md flex-col items-center gap-2 p-6">
              <h2 className="text-xl font-semibold tracking-tight">OpenDesign 工程助手</h2>
              <p className="text-sm text-muted-foreground">
                描述您希望完成的工作、建模需求或仿真操作，Agent 将为您提供工程辅助。
              </p>
            </div>
          </div>
        </ThreadPrimitive.Empty>
        <div className="mx-auto flex w-full max-w-3xl flex-col gap-4">
          <ThreadPrimitive.Messages
            components={{ UserMessage, AssistantMessage }}
          />
        </div>
      </ThreadPrimitive.Viewport>

      {showComposer ? (
        <div className="relative mx-auto w-full max-w-3xl px-4 pb-4">
          <ThreadPrimitive.ScrollToBottom asChild>
            <TooltipIconButton
              tooltip="跳至底部"
              variant="outline"
              className="absolute right-6 -top-10 z-10 size-8 rounded-full border bg-background/90 shadow-md backdrop-blur-xs hover:bg-accent"
            >
              <ArrowDownIcon className="size-4" />
            </TooltipIconButton>
          </ThreadPrimitive.ScrollToBottom>
          <ThreadFollowupSuggestions />
          {composer ?? <DefaultComposer />}
        </div>
      ) : null}
    </ThreadPrimitive.Root>
  );
}

function DefaultComposer() {
  return (
    <ComposerPrimitive.Root className="flex w-full flex-col gap-2 rounded-2xl border bg-card p-3 shadow-md transition-focus-within focus-within:ring-2 focus-within:ring-ring">
      <ComposerAttachments />
      <ComposerPrimitive.Input
        aria-label="发送任务消息"
        className="min-h-11 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm outline-none placeholder:text-muted-foreground"
        placeholder="描述工程任务或模型建图要求..."
      />
      <div className="flex items-center justify-between pt-1">
        <div className="flex items-center gap-1.5">
          <ComposerAddAttachment />
        </div>
        <div className="flex items-center gap-2">
          <ModelSelector align="end" />
          <AuiIf condition={(s) => !s.thread.isRunning}>
            <ComposerPrimitive.Send asChild>
              <Button size="icon-sm" className="rounded-xl">
                <SendIcon className="size-4" />
              </Button>
            </ComposerPrimitive.Send>
          </AuiIf>
          <AuiIf condition={(s) => s.thread.isRunning}>
            <ComposerPrimitive.Cancel asChild>
              <Button size="icon-sm" variant="destructive" className="rounded-xl">
                <SquareIcon className="size-3.5 fill-current" />
              </Button>
            </ComposerPrimitive.Cancel>
          </AuiIf>
        </div>
      </div>
    </ComposerPrimitive.Root>
  );
}
