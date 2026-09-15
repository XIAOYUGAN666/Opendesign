"use client";

import { useState } from "react";
import { AlertCircleIcon, ChevronDownIcon } from "lucide-react";
import type {
  ToolCallMessagePartComponent,
  ToolCallMessagePartStatus,
} from "@assistant-ui/react";

import { ToolCall } from "@/components/assistant-ui/elements/tool-call";
import {
  ToolFallbackArgs,
  ToolFallbackContent,
  ToolFallbackResult,
  ToolFallbackRoot,
} from "@/components/assistant-ui/elements/tool-fallback.aui";
import { CollapsibleTrigger } from "@/components/ui/collapsible";

type ToolPhase = ToolCallMessagePartStatus["type"];

export function toDisplayText(value: unknown, phase: ToolPhase): string {
  if (value === undefined)
    return phase === "running" ? "工具仍在运行" : "工具未返回可展示结果";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2) ?? "工具结果无法展示";
  } catch {
    return "工具结果无法展示";
  }
}

function exceptionalLabel(
  status: ToolCallMessagePartStatus,
  isError?: boolean,
) {
  if (isError) return "工具调用失败";
  if (status.type === "requires-action") return "工具等待审批";
  if (status.type === "incomplete" && status.reason === "cancelled")
    return "工具调用已取消";
  if (status.type === "incomplete") return "工具调用未完成";
  return "工具状态不可用";
}

function ProjectToolStateDisclosure({
  toolName,
  argsText,
  result,
  status,
  isError,
}: {
  toolName: string;
  argsText: string;
  result: unknown;
  status: ToolCallMessagePartStatus;
  isError?: boolean;
}) {
  const pending = status.type === "requires-action";
  const [open, setOpen] = useState(pending);
  const label = exceptionalLabel(status, isError);
  return (
    <ToolFallbackRoot open={open} onOpenChange={setOpen}>
      <CollapsibleTrigger className="text-muted-foreground hover:text-foreground flex min-w-0 items-center gap-2 py-1.5 text-sm transition-colors outline-none">
        <AlertCircleIcon className="size-4 shrink-0" aria-hidden />
        <span className="min-w-0 break-words text-start">
          {label}: <b>{toolName}</b>
        </span>
        <ChevronDownIcon className="size-4 shrink-0 -rotate-90 transition-transform group-data-open/trigger:rotate-0 motion-reduce:transition-none" />
      </CollapsibleTrigger>
      <ToolFallbackContent>
        {pending && <p>正在等待审批，请在审批卡中作出决定。</p>}
        <ToolFallbackArgs argsText={argsText} />
        <ToolFallbackResult result={toDisplayText(result, status.type)} />
      </ToolFallbackContent>
    </ToolFallbackRoot>
  );
}

export const ProjectToolCallPresentation: ToolCallMessagePartComponent = ({
  toolCallId,
  toolName,
  args,
  argsText,
  result,
  status,
  isError,
  timing,
}) => {
  void toolCallId;
  void args;
  void timing;
  const normal =
    !isError && (status.type === "running" || status.type === "complete");
  const [open, setOpen] = useState(status.type === "running");
  if (normal) {
    return (
      <ToolCall
        label="已调用工具"
        activeLabel="正在调用工具"
        query={toolName}
        request={argsText}
        result={toDisplayText(result, status.type)}
        running={status.type === "running"}
        open={open}
        onOpenChange={setOpen}
        className="max-w-none"
      />
    );
  }
  return (
    <ProjectToolStateDisclosure
      toolName={toolName}
      argsText={argsText}
      result={result}
      status={status}
      isError={isError}
    />
  );
};
