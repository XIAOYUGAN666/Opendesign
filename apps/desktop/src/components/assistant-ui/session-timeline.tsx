"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  FileTextIcon,
  PenLineIcon,
  SearchIcon,
  SparklesIcon,
  SquareTerminalIcon,
  WrenchIcon,
  ChevronRightIcon,
  type LucideIcon,
} from "lucide-react";
import { useAuiState, useMessageTiming } from "@assistant-ui/react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";
import { collapsePanel, ShimmerLabel } from "@/components/assistant-ui/elements/surfaces";
import {
  ToolTimeline,
  type TimelineStep,
  type ToolTimelineStepContext,
} from "@/components/assistant-ui/elements/tool-timeline";
import { ToolCall } from "@/components/assistant-ui/elements/tool-call";

function formatDuration(seconds: number): string {
  const total = Math.max(1, Math.floor(seconds));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h > 0) {
    return `${h}h ${m}m ${s}s`;
  }
  if (m > 0) {
    return `${m}m ${s}s`;
  }
  return `${s}s`;
}

function getToolActionInfo(toolName: string): { verb: string; icon: LucideIcon } {
  const name = toolName.toLowerCase();
  if (
    name.includes("edit") ||
    name.includes("write") ||
    name.includes("replace") ||
    name.includes("patch") ||
    name.includes("modify") ||
    name.includes("update")
  ) {
    return { verb: "编辑", icon: PenLineIcon };
  }
  if (
    name.includes("pwsh") ||
    name.includes("terminal") ||
    name.includes("command") ||
    name.includes("exec") ||
    name.includes("run") ||
    name.includes("bash") ||
    name.includes("cmd") ||
    name.includes("sh") ||
    name.includes("script")
  ) {
    return { verb: "Pwsh", icon: SquareTerminalIcon };
  }
  if (
    name.includes("read") ||
    name.includes("view") ||
    name.includes("file") ||
    name.includes("cat") ||
    name.includes("load") ||
    name.includes("open") ||
    name.includes("doc")
  ) {
    return { verb: "读取", icon: FileTextIcon };
  }
  if (
    name.includes("search") ||
    name.includes("find") ||
    name.includes("grep") ||
    name.includes("lookup") ||
    name.includes("query") ||
    name.includes("knowledge") ||
    name.includes("list")
  ) {
    return { verb: "搜索", icon: SearchIcon };
  }
  return { verb: "运行", icon: WrenchIcon };
}

function formatPayload(value: unknown): string {
  if (value === undefined || value === null) return "（无）";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

function TimelineToolCallStep({
  part,
}: {
  part: {
    toolName: string;
    args?: unknown;
    argsText?: string;
    result?: unknown;
    status?: { type?: string };
  };
  active: boolean;
}) {
  const isRunning = part.status?.type === "running";
  const [userOpen, setUserOpen] = useState<boolean | null>(null);
  const prevRunningRef = useRef(isRunning);

  useEffect(() => {
    if (prevRunningRef.current && !isRunning) {
      setUserOpen(false);
    } else if (!prevRunningRef.current && isRunning) {
      setUserOpen(true);
    }
    prevRunningRef.current = isRunning;
  }, [isRunning]);

  const open = userOpen !== null ? userOpen : isRunning;
  const { verb, icon } = getToolActionInfo(part.toolName);
  const request = formatPayload(part.args ?? part.argsText);
  const result = isRunning ? "工具正在运行中…" : formatPayload(part.result);

  return (
    <ToolCall
      label={verb}
      activeLabel={verb}
      query={part.toolName}
      request={request}
      result={result}
      running={isRunning}
      open={open}
      onOpenChange={setUserOpen}
      icon={icon}
      className="w-full"
    />
  );
}

function TimelineReasoningStep({
  part,
  durationChip,
}: {
  part: {
    text?: string;
    status?: { type?: string };
  };
  active: boolean;
  durationChip: string;
}) {
  const isRunning = part.status?.type === "running";
  const [userOpen, setUserOpen] = useState<boolean | null>(null);
  const prevRunningRef = useRef(isRunning);

  useEffect(() => {
    if (prevRunningRef.current && !isRunning) {
      setUserOpen(false);
    } else if (!prevRunningRef.current && isRunning) {
      setUserOpen(true);
    }
    prevRunningRef.current = isRunning;
  }, [isRunning]);

  const open = userOpen !== null ? userOpen : isRunning;

  const scrollRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open || !isRunning) return;
    const scrollEl = scrollRef.current;
    const contentEl = contentRef.current;
    if (!scrollEl || !contentEl) return;

    let pinned = true;
    let lastScrollTop = scrollEl.scrollTop;
    let lastScrollHeight = scrollEl.scrollHeight;

    const isAtBottom = () =>
      Math.abs(scrollEl.scrollHeight - scrollEl.scrollTop - scrollEl.clientHeight) <= 8 ||
      scrollEl.scrollHeight <= scrollEl.clientHeight;

    const pin = () => {
      if (!pinned) return;
      scrollEl.scrollTop = scrollEl.scrollHeight;
    };

    const onScroll = () => {
      if (isAtBottom()) {
        pinned = true;
      } else if (
        scrollEl.scrollTop < lastScrollTop &&
        scrollEl.scrollHeight === lastScrollHeight
      ) {
        pinned = false;
      }
      lastScrollTop = scrollEl.scrollTop;
      lastScrollHeight = scrollEl.scrollHeight;
    };

    pin();
    scrollEl.addEventListener("scroll", onScroll);
    const observer = new ResizeObserver(pin);
    observer.observe(contentEl);

    return () => {
      scrollEl.removeEventListener("scroll", onScroll);
      observer.disconnect();
    };
  }, [open, isRunning, part.text]);

  return (
    <Collapsible
      data-slot="reasoning-step"
      open={open}
      onOpenChange={setUserOpen}
      className="w-full"
    >
      <CollapsibleTrigger className="group/step text-foreground/75 hover:text-foreground flex w-full items-center gap-2 rounded-md py-1 text-start text-[13.5px] transition-colors outline-none cursor-pointer">
        <SparklesIcon className="size-3.5 shrink-0 text-foreground/50" />
        <span className="shrink-0 font-medium text-foreground/90 relative inline-block leading-none">
          深度思考
        </span>
        <span className="bg-foreground/[0.06] text-foreground/70 rounded-md px-1.5 py-0.5 font-mono text-[11px] shrink-0">
          {isRunning ? "思考中…" : durationChip}
        </span>
        <div className="flex-1" />
        <ChevronRightIcon
          className={cn(
            "size-3.5 shrink-0 text-foreground/50 transition-all duration-200",
            open
              ? "opacity-100 rotate-90"
              : "opacity-0 group-hover/step:opacity-100 rotate-0",
          )}
        />
      </CollapsibleTrigger>
      <CollapsibleContent className={cn(collapsePanel, "outline-none")}>
        <div className="relative mt-1 ps-6 pe-2">
          {isRunning && (
            <div
              aria-hidden
              className="pointer-events-none absolute inset-x-0 top-0 z-10 h-4 bg-gradient-to-b from-background to-transparent"
            />
          )}
          <div
            ref={scrollRef}
            className="max-h-64 overflow-y-auto pt-1 pb-1 text-[13px] leading-relaxed text-foreground/75 whitespace-pre-wrap break-words"
          >
            <div ref={contentRef}>
              {part.text ? (
                part.text
              ) : (
                <span className="text-foreground/45 italic">思考中…</span>
              )}
            </div>
          </div>
          {isRunning && (
            <div
              aria-hidden
              className="pointer-events-none absolute inset-x-0 bottom-0 z-10 h-4 bg-gradient-to-t from-background to-transparent"
            />
          )}
        </div>
      </CollapsibleContent>
    </Collapsible>
  );
}

function TimelineWaitingStep() {
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const interval = setInterval(() => {
      setTick((t) => t + 1);
    }, 120);
    return () => clearInterval(interval);
  }, []);

  const pixelOffset = Math.floor(tick / 3);

  return (
    <div
      data-slot="timeline-waiting-step"
      className="text-foreground/75 flex w-full items-center gap-2 rounded-md py-1 text-start text-[13.5px]"
    >
      <div
        aria-hidden
        data-slot="loading-state"
        className="grid grid-cols-3 gap-0.5 size-3.5 shrink-0 place-items-center"
      >
        {Array.from({ length: 9 }, (_, index) => {
          const active = (index * 2 + pixelOffset) % 9 < 3;
          return (
            <span
              key={index}
              className={cn(
                "bg-foreground/75 size-[3px] rounded-full transition-opacity duration-300 motion-reduce:transition-none",
                active ? "opacity-90" : "opacity-20",
              )}
            />
          );
        })}
      </div>
      <ShimmerLabel
        active
        className="shrink-0 font-medium text-foreground/90 relative inline-block leading-none"
      >
        正在思考中...
      </ShimmerLabel>
    </div>
  );
}

export function SessionTimeline() {
  const parts = useAuiState((s) => s.message.parts);
  const messageStatus = useAuiState((s) => s.message.status);
  const isStreaming = messageStatus?.type === "running";
  const timing = useMessageTiming();
  const [open, setOpen] = useState(Boolean(isStreaming));
  const wasStreamingRef = useRef(Boolean(isStreaming));
  const userInteractedRef = useRef(false);

  const lastTextIndex = useMemo(() => {
    for (let i = parts.length - 1; i >= 0; i--) {
      if (parts[i].type === "text") return i;
    }
    return -1;
  }, [parts]);

  const hasVisibleFinalText = useMemo(() => {
    return (
      lastTextIndex !== -1 &&
      Boolean((parts[lastTextIndex] as { text?: string })?.text?.trim())
    );
  }, [parts, lastTextIndex]);

  const hasRunningProcess = useMemo(() => {
    return parts.some(
      (part) =>
        (part.type === "tool-call" || part.type === "reasoning") &&
        part.status?.type === "running",
    );
  }, [parts]);

  useEffect(() => {
    if (isStreaming && !wasStreamingRef.current) {
      userInteractedRef.current = false;
      setOpen(!hasVisibleFinalText);
    } else if (!isStreaming && wasStreamingRef.current) {
      setOpen(false);
    } else if (isStreaming && !userInteractedRef.current) {
      if (hasVisibleFinalText && !hasRunningProcess) {
        setOpen(false);
      }
    }
    wasStreamingRef.current = Boolean(isStreaming);
  }, [isStreaming, hasVisibleFinalText, hasRunningProcess]);

  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const startTimeRef = useRef<number | null>(null);
  const finalDurationRef = useRef<number | null>(null);

  useEffect(() => {
    if (isStreaming) {
      if (!startTimeRef.current) {
        startTimeRef.current = Date.now();
      }
      const interval = setInterval(() => {
        if (startTimeRef.current) {
          setElapsedSeconds(
            Math.max(1, Math.floor((Date.now() - startTimeRef.current) / 1000)),
          );
        }
      }, 1000);
      return () => clearInterval(interval);
    } else {
      if (startTimeRef.current && finalDurationRef.current === null) {
        const wallSec = Math.max(
          1,
          Math.floor((Date.now() - startTimeRef.current) / 1000),
        );
        const streamSec = timing?.totalStreamTime
          ? Math.max(1, Math.round(timing.totalStreamTime / 1000))
          : 0;
        const finalSec = Math.max(wallSec, streamSec);
        finalDurationRef.current = finalSec;
        setElapsedSeconds(finalSec);
      }
    }
  }, [isStreaming, timing?.totalStreamTime]);

  type MessagePart = (typeof parts)[number];
  type StepItem =
    | {
        readonly type: "reasoning";
        readonly step: TimelineStep;
        readonly part: Extract<MessagePart, { type: "reasoning" }>;
        readonly durationChip: string;
      }
    | {
        readonly type: "tool-call";
        readonly step: TimelineStep;
        readonly part: Extract<MessagePart, { type: "tool-call" }>;
      }
    | {
        readonly type: "text";
        readonly step: TimelineStep;
        readonly text: string;
      }
    | {
        readonly type: "waiting";
        readonly step: TimelineStep;
      };

  const stepItems = useMemo<readonly StepItem[]>(() => {
    const list: StepItem[] = [];
    for (let i = 0; i < parts.length; i++) {
      const part = parts[i];
      if (part.type === "reasoning") {
        const isRunning = part.status?.type === "running";
        list.push({
          type: "reasoning",
          step: {
            id: (part as { id?: string }).id ?? `reasoning-${i}`,
            verb: "深度思考",
            chip: isRunning ? "思考中…" : "已完成",
            icon: SparklesIcon,
          },
          part: part as Extract<MessagePart, { type: "reasoning" }>,
          durationChip: "已完成",
        });
      } else if (part.type === "tool-call") {
        const { verb, icon } = getToolActionInfo(part.toolName);
        const isRunning = part.status?.type === "running";
        list.push({
          type: "tool-call",
          step: {
            id: part.toolCallId ?? `tool-${i}`,
            verb,
            chip: isRunning ? `${part.toolName} 运行中…` : part.toolName,
            icon,
          },
          part: part as Extract<MessagePart, { type: "tool-call" }>,
        });
      } else if (part.type === "text" && i !== lastTextIndex) {
        const textContent = (part as { text?: string }).text ?? "";
        if (textContent.trim()) {
          list.push({
            type: "text",
            step: {
              id: `text-${i}`,
              verb: "",
              chip: "",
              icon: FileTextIcon,
            },
            text: textContent,
          });
        }
      }
    }

    if (isStreaming) {
      const isToolRunning = parts.some(
        (part) => part.type === "tool-call" && part.status?.type === "running",
      );
      const hasVisibleFinalText =
        lastTextIndex !== -1 &&
        Boolean((parts[lastTextIndex] as { text?: string })?.text?.trim());

      if (!hasVisibleFinalText && !isToolRunning) {
        list.push({
          type: "waiting",
          step: {
            id: "active-waiting",
            verb: "正在思考中...",
            chip: "",
            icon: SparklesIcon,
          },
        });
      }
    }

    return list;
  }, [parts, lastTextIndex, isStreaming]);

  const steps = useMemo(
    () => stepItems.map((item) => item.step),
    [stepItems],
  );

  const renderStep = useCallback(
    ({ index, active }: ToolTimelineStepContext) => {
      const item = stepItems[index];
      if (!item) return null;
      if (item.type === "reasoning") {
        return (
          <TimelineReasoningStep
            part={item.part}
            active={active}
            durationChip={item.durationChip}
          />
        );
      }
      if (item.type === "tool-call") {
        return <TimelineToolCallStep part={item.part} active={active} />;
      }
      if (item.type === "text") {
        return (
          <div className="py-1 text-[13.5px] leading-relaxed text-foreground/80 whitespace-pre-wrap break-words">
            {item.text}
          </div>
        );
      }
      if (item.type === "waiting") {
        return <TimelineWaitingStep />;
      }
      return null;
    },
    [stepItems],
  );

  if (steps.length === 0) {
    return null;
  }

  const calculatedSeconds =
    finalDurationRef.current ??
    (isStreaming
      ? Math.max(1, elapsedSeconds)
      : timing?.totalStreamTime
        ? Math.max(1, Math.round(timing.totalStreamTime / 1000))
        : Math.max(1, elapsedSeconds));
  const durationText = `用时 ${formatDuration(calculatedSeconds)}`;

  return (
    <ToolTimeline
      steps={steps}
      visibleSteps={steps.length}
      streaming={isStreaming}
      open={open}
      onOpenChange={(next) => {
        userInteractedRef.current = true;
        setOpen(next);
      }}
      restingLabel={durationText}
      activeLabel={durationText}
      stats={[]}
      renderStep={renderStep}
      className="my-1.5"
    />
  );
}
