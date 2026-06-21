import { useState } from "react";
import { AssistantShell } from "./assistant/AssistantShell";
import { RuntimeProvider } from "./assistant/RuntimeProvider";
import { ComposerMcpToolbar } from "./mcp/ComposerMcpToolbar";
import { McpProviderSheet } from "./mcp/McpProviderSheet";
import {
  RFEM_PROVIDER_ID,
  ToolRegistryProvider,
} from "./mcp/ToolRegistryProvider";

export function App() {
  const [detailsProviderId, setDetailsProviderId] = useState<string | null>(null);

  return (
    <RuntimeProvider>
      <ToolRegistryProvider>
        <AssistantShell
          composerToolbar={
            <ComposerMcpToolbar onOpenDetails={setDetailsProviderId} />
          }
        />
        <McpProviderSheet
          open={detailsProviderId !== null}
          providerId={detailsProviderId ?? RFEM_PROVIDER_ID}
          onOpenChange={(open) => {
            if (!open) setDetailsProviderId(null);
          }}
        />
      </ToolRegistryProvider>
    </RuntimeProvider>
  );
}
