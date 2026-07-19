import { ChevronDownIcon } from "lucide-react";
import { useState } from "react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { buttonInteractionClasses } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useApprovalRuntime } from "./ApprovalRuntimeProvider";
import type { ApprovalMode } from "./types";

export const MODE_OPTIONS = [
  {
    value: "manual",
    label: "Manual",
    description: "Ask before tools that are not already allowed.",
  },
  {
    value: "auto",
    label: "Auto",
    description: "Review tool calls automatically and ask when needed.",
  },
  {
    value: "skip",
    label: "Skip",
    description: "Skip ordinary approval checks for this task.",
  },
] as const satisfies readonly {
  value: ApprovalMode;
  label: string;
  description: string;
}[];

function labelFor(mode: ApprovalMode, autoDegraded: boolean): string {
  const label = MODE_OPTIONS.find((option) => option.value === mode)?.label ?? "Auto";
  return mode === "auto" && autoDegraded ? "Auto · Approval required" : label;
}

export function ApprovalModeSelectorView({
  mode,
  autoDegraded,
  disabled = false,
  onModeChange,
}: {
  mode: ApprovalMode;
  autoDegraded: boolean;
  disabled?: boolean;
  onModeChange(mode: ApprovalMode): void;
}) {
  const label = labelFor(mode, autoDegraded);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label={`审批模式：${label}`}
        disabled={disabled}
        type="button"
        className={cn(
          buttonInteractionClasses,
          "inline-flex h-7 shrink-0 items-center gap-1 rounded-md px-2 text-xs text-muted-foreground hover:bg-accent hover:text-accent-foreground disabled:pointer-events-none disabled:opacity-50",
        )}
      >
        {label}
        <ChevronDownIcon aria-hidden="true" className="size-3.5" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-72 p-1">
        {MODE_OPTIONS.map((option) => (
          <DropdownMenuItem
            key={option.value}
            onClick={() => onModeChange(option.value)}
            className="flex-col items-start gap-0.5 px-2 py-1.5"
          >
            <span className="font-medium">{option.label}</span>
            <span className="text-muted-foreground text-xs">
              {option.description}
            </span>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function ApprovalModeSelector() {
  const approval = useApprovalRuntime();
  const [selectionError, setSelectionError] = useState<string | undefined>();

  const handleModeChange = (nextMode: ApprovalMode) => {
    if (nextMode === approval.mode) return;
    setSelectionError(undefined);
    void approval.setMode(nextMode).then((saved) => {
      if (!saved) setSelectionError("审批模式未能保存。请重试。");
    });
  };

  return (
    <div className="relative">
      <ApprovalModeSelectorView
        autoDegraded={approval.autoDegraded}
        disabled={approval.controlsLocked || approval.isMutating}
        mode={approval.mode}
        onModeChange={handleModeChange}
      />
      {selectionError && (
        <span className="sr-only" role="status">
          {selectionError}
        </span>
      )}
    </div>
  );
}
