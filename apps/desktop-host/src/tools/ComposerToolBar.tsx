import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { PlusIcon } from "lucide-react";
import { SearchToolButton } from "./SearchToolButton";
import { ToolMenu } from "./ToolMenu";

type ComposerToolBarProps = {
  className?: string;
};

export function ComposerToolBar({ className }: ComposerToolBarProps) {
  return (
    <div
      data-slot="composer-tool-bar"
      className={cn("flex min-h-7 min-w-0 items-center gap-1.5", className)}
    >
      <Button type="button" size="xs" variant="ghost" aria-label="添加">
        <PlusIcon className="size-3.5" />
      </Button>
      <SearchToolButton />
      <ToolMenu />
    </div>
  );
}
