import { useEffect, useState } from "react";
import { ShieldCheckIcon } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import {
  APPROVAL_MODE_LABELS,
  getApprovalModeSnapshot,
  setApprovalMode,
  type ApprovalMode,
} from "./approvalMode";

const MODES: ApprovalMode[] = ["request_approval", "auto_approve", "full_access"];

export function ApprovalModeSelector() {
  const [mode, setMode] = useState<ApprovalMode>(() => getApprovalModeSnapshot());
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const sync = () => setMode(getApprovalModeSnapshot());
    window.addEventListener("opendesign:approval-mode-change", sync);
    return () => window.removeEventListener("opendesign:approval-mode-change", sync);
  }, []);

  return (
    <DropdownMenu modal={false} open={open} onOpenChange={setOpen}>
      <DropdownMenuTrigger
        type="button"
        aria-label={`审批模式：${APPROVAL_MODE_LABELS[mode]}`}
        className={cn(buttonVariants({ variant: "ghost", size: "xs" }))}
        onClick={() => setOpen((current) => !current)}
      >
        <ShieldCheckIcon className="size-3.5" />
        {APPROVAL_MODE_LABELS[mode]}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" side="top">
        {MODES.map((item) => (
          <DropdownMenuItem
            key={item}
            onClick={() => {
              if (item === "full_access") {
                const accepted = window.confirm(
                  "完全访问权限会允许自动写入和执行外部工具。是否继续？",
                );
                if (!accepted) return;
              }
              setApprovalMode(item);
              setMode(item);
              setOpen(false);
            }}
          >
            {APPROVAL_MODE_LABELS[item]}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
