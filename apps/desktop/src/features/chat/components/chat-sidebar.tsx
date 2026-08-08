import { ChevronDown, Folder } from "lucide-react";
import { ThreadList } from "@/components/assistant-ui/thread-list";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { cn } from "@/lib/utils";
import { useState } from "react";

export function ChatSidebar() {
  const [isOpen, setIsOpen] = useState(true);

  return (
    <Collapsible
      open={isOpen}
      onOpenChange={setIsOpen}
      className="flex min-h-0 flex-col h-full bg-card"
    >
      <CollapsibleTrigger className="group flex items-center justify-between px-4 py-2 hover:bg-muted/50 w-full">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Folder className="h-4 w-4" />
          <span>对话历史</span>
        </div>
        <ChevronDown
          className={cn(
            "h-4 w-4 text-muted-foreground transition-transform duration-200",
            isOpen ? "rotate-180" : ""
          )}
        />
      </CollapsibleTrigger>
      <CollapsibleContent className="min-h-0 flex-1 overflow-hidden data-[state=closed]:animate-collapsible-up data-[state=open]:animate-collapsible-down flex flex-col">
        <ThreadList className="min-h-0 flex-1" />
      </CollapsibleContent>
    </Collapsible>
  );
}
