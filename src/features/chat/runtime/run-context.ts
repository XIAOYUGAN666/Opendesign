export type OpenDesignRunContext = {
  user_id: string;
  organization_id: string;
  workspace_id: string;
  project_id: string;
  model?: string;
  web_search_enabled: boolean;
  knowledge_enabled: boolean;
  enabled_mcp_servers: string[];
};

export function buildRunContext(input: Partial<OpenDesignRunContext> = {}): OpenDesignRunContext {
  return {
    user_id: input.user_id ?? "local-user",
    organization_id: input.organization_id ?? "local-organization",
    workspace_id: input.workspace_id ?? "local-workspace",
    project_id: input.project_id ?? "local-project",
    model: input.model,
    web_search_enabled: input.web_search_enabled ?? false,
    knowledge_enabled: input.knowledge_enabled ?? false,
    enabled_mcp_servers: input.enabled_mcp_servers ?? [],
  };
}

export function buildSubmitOptions(input: Partial<OpenDesignRunContext> = {}) {
  return {
    multitaskStrategy: "enqueue",
    context: buildRunContext(input),
  } as const;
}
