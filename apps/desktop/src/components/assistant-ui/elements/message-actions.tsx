"use client";

import { ActionBarPrimitive, AuiIf } from "@assistant-ui/react";
import { CheckIcon, CopyIcon } from "lucide-react";

import { TooltipIconButton } from "@/components/assistant-ui/elements/tooltip-icon-button";
import { cn } from "@/lib/utils";

/** Copy action for an assistant message, using the active assistant-ui runtime. */
export function MessageActions() {
  return (
    <ActionBarPrimitive.Root
      hideWhenRunning
      className={cn(
        "aui-assistant-action-bar-root -ms-1 flex gap-1 text-muted-foreground",
        "pointer-events-none opacity-0 transition-opacity duration-150",
        "group-hover/assistant-message:pointer-events-auto group-hover/assistant-message:opacity-100",
        "focus-within:pointer-events-auto focus-within:opacity-100",
      )}
    >
      <ActionBarPrimitive.Copy render={<TooltipIconButton tooltip="Copy" />}>
        <AuiIf condition={(state) => state.message.isCopied}>
          <CheckIcon className="animate-in zoom-in-50 fade-in duration-200 ease-out" />
        </AuiIf>
        <AuiIf condition={(state) => !state.message.isCopied}>
          <CopyIcon className="animate-in zoom-in-75 fade-in duration-150" />
        </AuiIf>
      </ActionBarPrimitive.Copy>
    </ActionBarPrimitive.Root>
  );
}
