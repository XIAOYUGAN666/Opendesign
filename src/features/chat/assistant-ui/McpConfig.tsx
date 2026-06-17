import { Settings2 } from "lucide-react";

import { buildOpenDesignMcpConnectors } from "../features/mcp/mcp-connectors";
import { createOpenDesignMcpStorage } from "../features/mcp/mcp-storage";

type McpConfigProps = {
  threadId: string;
};

export function McpConfig({ threadId }: McpConfigProps) {
  const connectors = buildOpenDesignMcpConnectors();
  const storage = createOpenDesignMcpStorage({ threadId });

  return (
    <button
      type="button"
      className="chat-icon-button"
      aria-label="配置 MCP"
      data-mcp-connectors={connectors.map((connector) => connector.id).join(",")}
      data-mcp-storage-thread={threadId}
      onClick={() => {
        void storage.load().catch(() => undefined);
      }}
    >
      <Settings2 aria-hidden="true" size={16} />
    </button>
  );
}
