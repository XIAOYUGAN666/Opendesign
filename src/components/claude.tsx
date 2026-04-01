"use client";

import {
  ActionBarPrimitive,
  AuiIf,
  ComposerPrimitive,
  MessagePrimitive,
  ThreadPrimitive,
} from "@assistant-ui/react";
import { Avatar } from "radix-ui";
import {
  ArrowUpIcon,
  ChevronDownIcon,
  ClipboardIcon,
  MixerHorizontalIcon,
  Pencil1Icon,
  PlusIcon,
  ReloadIcon,
} from "@radix-ui/react-icons";
import { ThumbsDown, ThumbsUp } from "lucide-react";
import { type FC, useEffect, useMemo, useState } from "react";
import { MarkdownText } from "./markdown-text";

type ClaudeThreadProps = {
  onRetryFailedTask?: () => void;
  canRetryFailedTask?: boolean;
};

type ToolCallPart = {
  type: "tool-call";
  toolCallId?: string;
  toolName?: string;
  args?: Record<string, unknown>;
  result?: unknown;
};

const ToolStepCard: FC<{ part: ToolCallPart }> = ({ part }) => {
  const toolName = typeof part.toolName === "string" ? part.toolName : "runtime_step";
  const status = String(part.result ?? "running").toLowerCase();
  const isRunning = status === "running";
  const inputSummary =
    part.args && typeof part.args.input_summary === "string" ? part.args.input_summary : "-";

  const statusLabel = useMemo(() => {
    if (status === "completed") return "已完成";
    if (status === "failed") return "失败";
    if (status === "cancelled") return "已取消";
    return "执行中";
  }, [status]);

  const statusClassName = useMemo(() => {
    if (status === "completed") return "text-emerald-700 bg-emerald-50 border-emerald-200";
    if (status === "failed") return "text-rose-700 bg-rose-50 border-rose-200";
    if (status === "cancelled") return "text-amber-700 bg-amber-50 border-amber-200";
    return "text-sky-700 bg-sky-50 border-sky-200";
  }, [status]);

  const [expanded, setExpanded] = useState<boolean>(true);

  useEffect(() => {
    if (isRunning) {
      setExpanded(true);
      return;
    }
    setExpanded(false);
  }, [isRunning]);

  return (
    <div className="mt-2 rounded-lg border border-[#ded9ce] bg-[#fbfaf7]">
      <button
        type="button"
        className="flex w-full items-center justify-between px-3 py-2 text-left"
        onClick={() => setExpanded((current) => !current)}
      >
        <span className="text-sm font-medium text-[#2f2c25]">执行步骤: {toolName}</span>
        <span className={`rounded-full border px-2 py-0.5 text-xs ${statusClassName}`}>{statusLabel}</span>
      </button>

      {expanded ? (
        <div className="border-t border-[#ece7dc] px-3 py-2 text-xs text-[#696358]">
          <div className="whitespace-pre-wrap break-words">输入: {inputSummary}</div>
        </div>
      ) : null}
    </div>
  );
};

export const ClaudeThread: FC<ClaudeThreadProps> = ({
  onRetryFailedTask,
  canRetryFailedTask = false,
}) => {
  return (
    <ThreadPrimitive.Root className="flex flex-col items-stretch h-full bg-[#f6f5f4] p-4 font-serif dark:bg-[#2b2a27]">
      <ThreadPrimitive.Viewport className="flex grow flex-col overflow-y-auto">
        <ThreadPrimitive.Messages>
          {() => (
            <ChatMessage
              onRetryFailedTask={onRetryFailedTask}
              canRetryFailedTask={canRetryFailedTask}
            />
          )}
        </ThreadPrimitive.Messages>
        <div aria-hidden="true" className="h-[200px]" />
      </ThreadPrimitive.Viewport>

      <ComposerPrimitive.Root className="mx-auto flex w-full max-w-3xl flex-col rounded-2xl border border-[#e5e5e5] bg-white p-0.5 shadow-sm transition-shadow duration-200 focus-within:ring-2 focus-within:ring-[#e5e5e5] dark:bg-[#1f1e1b]">
        <div className="m-3.5 flex flex-col gap-3.5">
          <div className="relative">
            <div className="wrap-break-word max-h-96 w-full overflow-y-auto">
              <ComposerPrimitive.Input
                placeholder="How can I help you today?"
                className="block min-h-6 w-full resize-none bg-transparent text-[#1a1a18] outline-none placeholder:text-[#9a9893] dark:text-[#eee] dark:placeholder:text-[#9a9893]"
                autoFocus
              />
            </div>
          </div>
          <div className="flex w-full items-center gap-2">
            <div className="relative flex min-w-0 flex-1 shrink items-center gap-2">
              <ComposerPrimitive.AddAttachment className="flex h-8 min-w-8 items-center justify-center overflow-hidden rounded-lg border border-[#00000015] bg-transparent px-1.5 text-[#6b6a68] transition-all hover:bg-[#f5f5f0] hover:text-[#1a1a18] active:scale-[0.98]">
                <PlusIcon width={16} height={16} />
              </ComposerPrimitive.AddAttachment>
              <button
                type="button"
                className="flex h-8 min-w-8 items-center justify-center overflow-hidden rounded-lg border border-[#00000015] bg-transparent px-1.5 text-[#6b6a68] transition-all hover:bg-[#f5f5f0] hover:text-[#1a1a18] active:scale-[0.98]"
                aria-label="Open tools menu"
              >
                <MixerHorizontalIcon width={16} height={16} />
              </button>
            </div>
            <button
              type="button"
              className="flex h-8 min-w-16 items-center justify-center gap-1 whitespace-nowrap rounded-md px-2 pr-2 pl-2.5 text-[#1a1a18] text-xs transition duration-300 hover:bg-[#f5f5f0] active:scale-[0.985]"
            >
              <span className="font-serif text-[14px]">GPT-4o</span>
              <ChevronDownIcon width={20} height={20} className="opacity-75" />
            </button>
            <AuiIf condition={(s) => !s.thread.isRunning}>
              <ComposerPrimitive.Send className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#ae5630] transition-colors hover:bg-[#c4633a] active:scale-95 disabled:pointer-events-none disabled:opacity-50">
                <ArrowUpIcon width={16} height={16} className="text-white" />
              </ComposerPrimitive.Send>
            </AuiIf>
            <AuiIf condition={(s) => s.thread.isRunning}>
              <ComposerPrimitive.Cancel
                title="取消"
                aria-label="取消"
                className="flex h-8 min-w-16 items-center justify-center gap-1 rounded-lg border border-[#d14926] px-2 text-xs text-[#d14926] transition-colors hover:bg-[#fff3ef]"
              >
                <span className="inline-block h-2.5 w-2.5 rounded-full border border-current" />
                <span>取消</span>
              </ComposerPrimitive.Cancel>
            </AuiIf>
          </div>
        </div>
      </ComposerPrimitive.Root>
    </ThreadPrimitive.Root>
  );
};

type ChatMessageProps = {
  onRetryFailedTask?: () => void;
  canRetryFailedTask?: boolean;
};

const ChatMessage: FC<ChatMessageProps> = ({ onRetryFailedTask, canRetryFailedTask = false }) => {
  return (
    <MessagePrimitive.Root className="group relative mx-auto mt-4 mb-4 block w-full max-w-3xl">
      <AuiIf condition={(s) => s.message.role === "user"}>
        <div className="group/user wrap-break-word relative inline-flex max-w-[75ch] flex-col gap-2 rounded-xl bg-[#DDD9CE] py-2.5 pr-6 pl-2.5 text-[#1a1a18] transition-all dark:bg-[#393937] dark:text-[#eee]">
          <div className="relative flex flex-row gap-2">
            <div className="shrink-0 self-start transition-all duration-300">
              <Avatar.Root className="flex h-7 w-7 shrink-0 select-none items-center justify-center rounded-full bg-[#1a1a18] font-bold text-[12px] text-white">
                <Avatar.Fallback>U</Avatar.Fallback>
              </Avatar.Root>
            </div>
            <div className="flex-1">
              <div className="relative grid grid-cols-1 gap-2 py-0.5">
                <div className="wrap-break-word whitespace-pre-wrap">
                  <MessagePrimitive.Parts>
                    {({ part }) => {
                      if (part.type === "text") return <MarkdownText />;
                      return null;
                    }}
                  </MessagePrimitive.Parts>
                </div>
              </div>
            </div>
          </div>
          <div className="pointer-events-none absolute right-2 bottom-0">
            <ActionBarPrimitive.Root
              autohide="not-last"
              className="pointer-events-auto min-w-max translate-x-1 translate-y-4 rounded-lg border-[#00000015] border-[0.5px] bg-white/80 p-0.5 opacity-0 shadow-sm backdrop-blur-sm transition group-hover/user:translate-x-0.5 group-hover/user:opacity-100"
            >
              <div className="flex items-center text-[#6b6a68]">
                <ActionBarPrimitive.Edit className="flex h-8 w-8 items-center justify-center rounded-md transition hover:bg-black/5 active:scale-95">
                  <Pencil1Icon width={20} height={20} />
                </ActionBarPrimitive.Edit>
              </div>
            </ActionBarPrimitive.Root>
          </div>
        </div>
      </AuiIf>

      <AuiIf condition={(s) => s.message.role === "assistant"}>
        <div className="relative mb-6 font-sans">
          <div className="relative leading-[1.65rem] text-sm">
            <div className="grid grid-cols-1 gap-2.5">
              <div className="wrap-break-word whitespace-normal pr-8 pl-2 font-sans text-base text-[#1a1a18]">
                <MessagePrimitive.Parts>
                  {({ part }) => {
                    if (part.type === "text") return <MarkdownText />;
                    if (part.type === "tool-call") {
                      return <ToolStepCard part={part as ToolCallPart} />;
                    }
                    return null;
                  }}
                </MessagePrimitive.Parts>

                <AuiIf
                  condition={(s) =>
                    Boolean(canRetryFailedTask) &&
                    s.message.role === "assistant" &&
                    Array.isArray(s.message.content) &&
                    s.message.content.some(
                      (part) =>
                        part.type === "text" &&
                        typeof part.text === "string" &&
                        part.text.includes("执行失败:"),
                    )
                  }
                >
                  <div className="mt-2 pl-2">
                    <button
                      type="button"
                      className="inline-flex h-8 items-center rounded-md border border-[#d14926] bg-[#fff3ef] px-3 text-xs font-medium text-[#d14926] transition hover:bg-[#ffe8df]"
                      onClick={() => {
                        onRetryFailedTask?.();
                      }}
                    >
                      重试
                    </button>
                  </div>
                </AuiIf>
              </div>
            </div>
          </div>
          <div className="pointer-events-none absolute inset-x-0 bottom-0 mt-4">
            <ActionBarPrimitive.Root
              hideWhenRunning
              autohide="not-last"
              className="pointer-events-auto flex w-full translate-y-12 flex-col items-end px-2 pt-2 transition opacity-0 group-hover:opacity-100"
            >
              <div className="flex items-center text-[#6b6a68] bg-[#fdfdfd] border border-gray-200 shadow-sm rounded-lg p-0.5">
                <ActionBarPrimitive.Copy className="flex h-8 w-8 items-center justify-center rounded-md transition hover:bg-black/5 active:scale-95">
                  <ClipboardIcon width={16} height={16} />
                </ActionBarPrimitive.Copy>
                <ActionBarPrimitive.FeedbackPositive className="flex h-8 w-8 items-center justify-center rounded-md transition hover:bg-black/5 active:scale-95">
                  <ThumbsUp width={14} height={14} />
                </ActionBarPrimitive.FeedbackPositive>
                <ActionBarPrimitive.FeedbackNegative className="flex h-8 w-8 items-center justify-center rounded-md transition hover:bg-black/5 active:scale-95">
                  <ThumbsDown width={14} height={14} />
                </ActionBarPrimitive.FeedbackNegative>
                <ActionBarPrimitive.Reload
                  title="重新生成"
                  aria-label="重新生成"
                  className="flex h-8 w-8 items-center justify-center rounded-md transition hover:bg-black/5 active:scale-95"
                >
                  <ReloadIcon width={16} height={16} />
                </ActionBarPrimitive.Reload>
              </div>
            </ActionBarPrimitive.Root>
          </div>
        </div>
      </AuiIf>
    </MessagePrimitive.Root>
  );
};
