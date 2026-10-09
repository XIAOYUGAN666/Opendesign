"use client";

import { useState, type PropsWithChildren } from "react";
import { groupPartByType, type AssistantState } from "@assistant-ui/react";
import { ChevronDownIcon } from "lucide-react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";

type Message = AssistantState["message"];
export type ChainOfThoughtPhase = "processing" | "reply" | "paused" | "settled";

const groupProcessPart = groupPartByType({
  reasoning: ["group-chainOfThought", "group-reasoning"],
  "tool-call": ["group-chainOfThought", "group-tool"],
  "standalone-tool-call": [],
});

/** Presentation only: message parts and status remain owned by the runtime. */
export function chainOfThoughtPresentation(
  parts: Message["parts"],
  status: Message["status"],
) {
  let boundary = -1;
  let blocked = status?.type === "requires-action";
  parts.forEach((part, index) => {
    if (part.type === "reasoning" || part.type === "tool-call") {
      boundary = index;
      blocked ||=
        part.status.type === "running" ||
        part.status.type === "requires-action";
    }
  });
  const hasReply =
    !blocked &&
    parts.some(
      (part, index) =>
        index > boundary && part.type === "text" && part.text.trim().length > 0,
    );
  const phase: ChainOfThoughtPhase =
    status?.type === "requires-action" || status?.type === "incomplete"
      ? "paused"
      : hasReply
        ? "reply"
        : status?.type === "running"
          ? "processing"
          : "settled";
  const processText = new Set(
    parts.filter(
      (part, index) => part.type === "text" && (index < boundary || blocked),
    ),
  );
  const groupBy: typeof groupProcessPart = (part, context) =>
    processText.has(part)
      ? ["group-chainOfThought"]
      : groupProcessPart(part, context);
  return {
    phase,
    processText,
    groupBy,
  };
}

/** A disclosure around an upstream GroupedParts group, never a second timeline. */
export function ChainOfThought({
  phase,
  status,
  children,
}: PropsWithChildren<{
  phase: ChainOfThoughtPhase;
  status: Message["status"];
}>) {
  const [disclosure, setDisclosure] = useState({
    phase,
    open: phase !== "reply",
  });
  if (disclosure.phase !== phase) {
    setDisclosure({
      phase,
      open:
        phase === "reply"
          ? false
          : phase === "settled"
            ? disclosure.open
            : true,
    });
  }
  const locked = phase === "processing";
  const label = locked
    ? "正在处理"
    : status?.type === "requires-action"
      ? "等待审批"
      : status?.type === "incomplete"
        ? status.reason === "cancelled"
          ? "已停止"
          : "运行中断"
        : phase === "reply"
          ? "过程记录"
          : "已完成";
  return (
    <Collapsible
      data-slot="aui_chain-of-thought"
      data-phase={phase}
      open={locked || disclosure.open}
      disabled={locked}
      onOpenChange={(open) => setDisclosure({ phase, open })}
      className="my-2"
    >
      <CollapsibleTrigger
        data-slot="aui_chain-of-thought-trigger"
        className="text-muted-foreground flex w-full items-center justify-between py-2 text-sm disabled:cursor-default"
      >
        <span aria-live="polite">{label}</span>
        <ChevronDownIcon className="size-4 transition-transform [[data-closed]_&]:-rotate-90" />
      </CollapsibleTrigger>
      <CollapsibleContent
        data-slot="aui_chain-of-thought-content"
        className="space-y-2"
      >
        {children}
      </CollapsibleContent>
    </Collapsible>
  );
}
