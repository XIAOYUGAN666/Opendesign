import { ApprovalModeSelector } from "@/assistant/ApprovalModeSelector";
import { CapabilityManagerButton } from "@/capabilities/CapabilityManagerButton";
import { cn } from "@/lib/utils";
import { SearchToolButton } from "./SearchToolButton";

type ComposerToolBarProps = {
  className?: string;
};

export function ComposerToolBar({ className }: ComposerToolBarProps) {
  return (
    <div
      data-slot="composer-tool-bar"
      className={cn("flex min-h-7 min-w-0 items-center gap-1.5", className)}
    >
      <SearchToolButton />
      <ApprovalModeSelector />
      <CapabilityManagerButton />
    </div>
  );
}
