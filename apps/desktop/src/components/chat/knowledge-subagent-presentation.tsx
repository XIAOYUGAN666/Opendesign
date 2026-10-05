"use client";

import { useId, useState } from "react";
import { BookOpenIcon, ChevronDownIcon } from "lucide-react";

type ChildStatus = "running" | "complete" | "error" | "stopped";

export function KnowledgeSubagentPresentation({
  status,
  phase,
  elapsed,
  evidenceCount,
  childSteps,
}: Readonly<{
  status: ChildStatus;
  phase: string;
  elapsed?: string;
  evidenceCount?: number;
  childSteps: readonly string[];
}>) {
  const [open, setOpen] = useState(false);
  const disclosureId = useId();
  return (
    <section
      aria-label="知识库研究员子代理活动"
      className="border-border bg-card max-w-none min-w-0 rounded-lg border px-3 py-2"
    >
      <button
        type="button"
        aria-expanded={open}
        aria-controls={disclosureId}
        onClick={() => setOpen((value) => !value)}
        className="focus-visible:ring-ring flex w-full min-w-0 items-center gap-2 rounded-sm text-left outline-none focus-visible:ring-2"
      >
        <BookOpenIcon
          className="text-muted-foreground size-4 shrink-0"
          aria-hidden
        />
        <span className="min-w-0 flex-1 text-sm font-medium">
          知识库研究员 · 子代理
        </span>
        {elapsed && (
          <span className="text-muted-foreground text-xs">{elapsed}</span>
        )}
        <ChevronDownIcon
          className={`size-4 shrink-0 transition-transform motion-reduce:transition-none ${open ? "rotate-180" : ""}`}
          aria-hidden
        />
      </button>
      <p aria-live="polite" className="text-muted-foreground mt-1 text-xs">
        {phase}
      </p>
      {open && (
        <div id={disclosureId} className="mt-2 min-w-0 border-t pt-2 text-sm">
          <p>
            {status === "running"
              ? "正在整理检索证据"
              : evidenceCount === undefined
                ? "证据数量待确认"
                : `已找到 ${evidenceCount} 条证据`}
          </p>
          {childSteps.length > 0 && (
            <ol className="mt-1 space-y-1">
              {childSteps.map((step, index) => (
                <li key={`${index}-${step}`} className="min-w-0 break-words">
                  {step}
                </li>
              ))}
            </ol>
          )}
        </div>
      )}
    </section>
  );
}
