export type McpConnectorStatus = {
  connector_id: string;
  ready: boolean;
  running: boolean;
  auth_required: boolean;
  status: string;
  error?: string;
};

export type McpCapabilityDescriptor = {
  type: "tool" | "resource" | "prompt";
  connector_id: string;
  name: string;
  canonical_name: string;
  description?: string;
  input_schema?: Record<string, unknown>;
  risk_level?: "read" | "high" | string;
  requires_confirmation?: boolean;
  enabled_by_default?: boolean;
  display?: {
    title?: string;
    icon?: string;
    renderer_key?: string;
    summary_fields?: string[];
    category?: string;
  };
};

export type McpCatalogEntry = {
  connector_id: string;
  name: string;
  description?: string;
};

export type McpCapabilityCatalog = {
  tools: McpCapabilityDescriptor[];
  resources: McpCatalogEntry[];
  prompts: McpCatalogEntry[];
};

export type McpConnector = {
  connector_id: string;
  display_name: string;
  vendor: string;
  runtime_type: "local" | "remote" | string;
  transport: string;
  auth_modes: string[];
  display: Record<string, unknown>;
  status: McpConnectorStatus;
  capability_counts: { tools: number; resources: number; prompts: number };
  custom_server_supported: boolean;
};

export type ThreadMcpSettings = {
  catalog_revision?: string;
  thread_id: string;
  enabled_connectors: string[];
  enabled_tools: Record<string, string[]>;
  disabled_tools: Record<string, string[]>;
  updated_at: string;
};
