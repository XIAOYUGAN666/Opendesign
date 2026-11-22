"use client";

import { Check, ChevronDown, Copy, Minimize2 } from "lucide-react";
import {
  CollapsibleContent,
  CollapsibleRoot,
  CollapsibleTrigger,
} from "@/components/assistant-ui/elements/collapsible-root";
import { TooltipIconButton } from "@/components/assistant-ui/elements/tooltip-icon-button";
import { useCopyToClipboard } from "@/hooks/use-copy-to-clipboard";
import type { ContextCompactionRecord } from "@/lib/agent-server/generated/presentation-contract";

export function ContextCompaction({
  record,
}: {
  record: ContextCompactionRecord;
}) {
  const { isCopied, copyToClipboard } = useCopyToClipboard();
  return (
    <CollapsibleRoot data-slot="context-compaction">
      <CollapsibleTrigger className="text-muted-foreground hover:text-foreground flex items-center gap-2 py-1 text-xs">
        <Minimize2 aria-hidden className="size-3.5" />
        压缩上下文
        {record.failed ? <span className="text-destructive">失败</span> : null}
        <ChevronDown aria-hidden className="size-3" />
      </CollapsibleTrigger>
      <CollapsibleContent>
        {record.failed ? (
          <p className="text-muted-foreground text-xs">未能完成上下文压缩。</p>
        ) : record.summary ? (
          <div className="bg-muted/40 relative rounded-xl border">
            <div className="absolute end-2 top-1">
              <TooltipIconButton
                tooltip={isCopied ? "已复制摘要" : "复制摘要"}
                onClick={() => copyToClipboard(record.summary ?? "")}
              >
                {isCopied ? <Check aria-hidden /> : <Copy aria-hidden />}
              </TooltipIconButton>
            </div>
            <div
              tabIndex={0}
              aria-label="压缩后的对话摘要"
              className="max-h-[min(280px,35vh)] overflow-auto overscroll-contain px-3 pt-8 pb-3 text-xs whitespace-pre-wrap"
            >
              {record.summary}
            </div>
          </div>
        ) : null}
      </CollapsibleContent>
    </CollapsibleRoot>
  );
}
