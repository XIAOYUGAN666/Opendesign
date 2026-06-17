import { defineConnector, type MCPConnector } from "@assistant-ui/react-mcp";

export type OpenDesignMcpConnectorPreset = {
  id: string;
  name: string;
  transport: "http" | "sse";
  url: string;
  auth: { type: "none" } | { type: "bearer"; token_ref: string };
  profile: "read_only" | "advanced";
};

export function buildOpenDesignMcpConnectors(): OpenDesignMcpConnectorPreset[] {
  return [
    {
      id: "rfem",
      name: "RFEM",
      transport: "http",
      url: "http://127.0.0.1:8100/mcp",
      auth: { type: "bearer", token_ref: "rfem.internal_token" },
      profile: "read_only",
    },
  ];
}

export function toAssistantUiMcpConnector(
  preset: OpenDesignMcpConnectorPreset,
): MCPConnector {
  return defineConnector({
    id: preset.id,
    name: preset.name,
    url: preset.url,
    auth: { type: "none" },
  });
}
