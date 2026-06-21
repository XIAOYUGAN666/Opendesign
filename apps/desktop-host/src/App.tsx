import { useEffect, useState } from "react";
import { AssistantShell } from "./assistant/AssistantShell";
import { RuntimeProvider } from "./assistant/RuntimeProvider";
import { getToolRegistry, startAgentServer, startMcpServer } from "./lib/commands";
import type { ToolRegistrySnapshot } from "./lib/toolRegistry";
import { McpServerList } from "./mcp/McpServerList";

export function App() {
  const [registry, setRegistry] = useState<ToolRegistrySnapshot | null>(null);

  useEffect(() => {
    startAgentServer().then(() => getToolRegistry().then(setRegistry)).catch(console.error);
  }, []);

  return (
    <RuntimeProvider>
      <AssistantShell
        toolsPanel={
          <McpServerList
            registry={registry}
            onStartRfem={() => startMcpServer("dlubal-rfem").then(setRegistry)}
          />
        }
      />
    </RuntimeProvider>
  );
}
