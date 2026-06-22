import { Button } from "@/components/ui/button";
import { SearchIcon } from "lucide-react";
import { useToolRegistry } from "./ToolRegistryProvider";

const NATIVE_PROVIDER_ID = "opendesign-agent-native";
const WEB_SEARCH_TOOL_NAME = "web_search";

export function SearchToolButton() {
  const registry = useToolRegistry();
  const tool = registry.tools.find(
    (candidate) =>
      candidate.provider === NATIVE_PROVIDER_ID &&
      candidate.name === WEB_SEARCH_TOOL_NAME,
  );
  const enabled = Boolean(tool?.enabled);

  return (
    <Button
      type="button"
      size="xs"
      variant={enabled ? "secondary" : "ghost"}
      aria-pressed={enabled}
      aria-label={enabled ? "关闭网页搜索工具" : "开启网页搜索工具"}
      disabled={!tool || registry.isMutating}
      onClick={() =>
        void registry.setToolEnabled(
          NATIVE_PROVIDER_ID,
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
