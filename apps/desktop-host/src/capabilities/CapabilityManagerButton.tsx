import { SlidersHorizontalIcon } from "lucide-react";
import {
  Popover,
  PopoverContent,
  PopoverHeader,
  PopoverTitle,
  PopoverTrigger,
} from "@/components/ui/popover";
import { useCapabilityManager } from "./CapabilityManagerProvider";
import { CapabilityManagerPanel } from "./CapabilityManagerPanel";

export function CapabilityManagerButton() {
  const manager = useCapabilityManager();

  return (
    <Popover>
      <PopoverTrigger
        aria-label="打开能力管理"
        className="hover:bg-muted focus-visible:ring-ring/50 inline-flex h-7 items-center gap-1.5 rounded-md px-2 text-xs text-muted-foreground outline-none focus-visible:ring-2"
      >
        <SlidersHorizontalIcon className="size-3.5" />
        能力
        <span className="rounded-full bg-muted px-1.5 py-0.5">
          {manager.enabledCount}/{manager.capabilities.length}
        </span>
      </PopoverTrigger>
      <PopoverContent
        side="top"
        align="start"
        sideOffset={10}
        className="w-[min(92vw,38rem)] p-3"
      >
        <PopoverHeader>
          <PopoverTitle render={<h2 />} className="text-sm">
            能力管理
          </PopoverTitle>
        </PopoverHeader>
        <div className="mt-3">
          <CapabilityManagerPanel
            capabilities={manager.capabilities}
            catalog={manager.catalog}
            isMutating={manager.isMutating}
            onToggle={(providerId, toolName, enabled) =>
              void manager.setCapabilityEnabled(providerId, toolName, enabled)
            }
            onConnectProvider={(request) => void manager.connectProvider(request)}
          />
        </div>
      </PopoverContent>
    </Popover>
  );
}
