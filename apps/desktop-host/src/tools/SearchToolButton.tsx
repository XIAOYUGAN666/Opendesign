import { Button } from "@/components/ui/button";
import { useCapabilityManager } from "@/capabilities/CapabilityManagerProvider";
import { SearchIcon } from "lucide-react";

const SYSTEM_PROVIDER_ID = "opendesign-system";
const WEB_SEARCH_TOOL_NAME = "web_search";

export function SearchToolButton() {
  const manager = useCapabilityManager();
  const tool = manager.capabilities.find(
    (candidate) =>
      candidate.providerId === SYSTEM_PROVIDER_ID &&
      candidate.toolName === WEB_SEARCH_TOOL_NAME,
  );
  const enabled = Boolean(tool?.enabled);

  return (
    <Button
      type="button"
      size="xs"
      variant={enabled ? "secondary" : "ghost"}
      aria-pressed={enabled}
      aria-label={enabled ? "关闭网页搜索工具" : "开启网页搜索工具"}
      disabled={!tool || manager.isMutating}
      onClick={() =>
        void manager.setCapabilityEnabled(
          SYSTEM_PROVIDER_ID,
          WEB_SEARCH_TOOL_NAME,
          !enabled,
        )
      }
    >
      <SearchIcon className="size-3.5" />
      搜索
    </Button>
  );
}
