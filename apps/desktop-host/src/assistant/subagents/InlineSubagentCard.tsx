import { useEffect, useRef, useState, type PropsWithChildren } from "react";
import type { ToolCallMessagePartStatus } from "@assistant-ui/react";
import type { SubagentDiscoverySnapshot } from "@assistant-ui/react-langchain";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { automaticOpenForTransition, defaultOpenForStatus, resolveSubagentCardStatus } from "./subagentCardState";

type Props = PropsWithChildren<{ subagent: SubagentDiscoverySnapshot; taskStatus: ToolCallMessagePartStatus; taskInputFallback?: string }>;

export function InlineSubagentCard({ children, subagent, taskStatus, taskInputFallback }: Props) {
  const status = resolveSubagentCardStatus(taskStatus, subagent.status);
  const [open, setOpen] = useState(() => defaultOpenForStatus(status));
  const previousStatus = useRef(status);
  useEffect(() => {
    const nextOpen = automaticOpenForTransition(previousStatus.current, status);
    previousStatus.current = status;
    if (nextOpen !== undefined) setOpen(nextOpen);
  }, [status]);
  const duration = subagent.completedAt ? subagent.completedAt.getTime() - subagent.startedAt.getTime() : undefined;
  const error = subagent.error ?? (taskStatus.type === "incomplete" && taskStatus.reason === "error" ? String(taskStatus.error ?? "Subagent failed.") : undefined);
  return <Collapsible open={open} onOpenChange={setOpen} className="my-2 rounded-lg border bg-muted/20">
    <CollapsibleTrigger aria-expanded={open} className="flex w-full items-center justify-between gap-3 p-3 text-left">
      <span className="font-medium">{subagent.name}</span><span className="text-muted-foreground text-xs">{status}{duration !== undefined ? ` · ${duration}ms` : ""}</span>
    </CollapsibleTrigger>
    {open ? <CollapsibleContent className="border-t p-3">
      <p className="text-muted-foreground mb-3 text-xs whitespace-pre-wrap">{subagent.taskInput ?? taskInputFallback ?? "No task description."}</p>
      <dl className="text-muted-foreground mb-3 grid gap-1 text-xs"><div><dt className="inline">Started: </dt><dd className="inline"><time dateTime={subagent.startedAt.toISOString()}>{subagent.startedAt.toLocaleString()}</time></dd></div>{subagent.completedAt ? <div><dt className="inline">Completed: </dt><dd className="inline"><time dateTime={subagent.completedAt.toISOString()}>{subagent.completedAt.toLocaleString()}</time></dd></div> : null}</dl>
      {error ? <p role="alert">{error}</p> : null}{status === "cancelled" ? <p role="status">cancelled</p> : null}{children}
    </CollapsibleContent> : null}
  </Collapsible>;
}
