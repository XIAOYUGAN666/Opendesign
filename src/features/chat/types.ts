import type { AssembledToolCall, ToolCallStatus } from "@langchain/react";
import type {
  ModelSelection,
  ModelTraceItem,
  SelectedModel,
} from "./components/model-selector/modelSelectorTypes";

export type ToolCallDisplayStatus = ToolCallStatus | "waiting";

export type AgentStateMcpSnapshot = {
  enabled_connectors: string[];
  enabled_tools: string[];
  catalog_revision: string;
  skill_injections?: { connector_id?: string; name: string; level: string }[];
};

export type AgentState = {
  messages: unknown[];
  web_search_enabled?: boolean;
  dlubal_knowledge_enabled?: boolean;
  mcp?: AgentStateMcpSnapshot;
  model_selection?: ModelSelection;
  selected_model?: SelectedModel;
  model_trace?: ModelTraceItem[];
  mcp_enabled_servers?: string[];
  last_knowledge_results?: unknown[];
  pending_tool_approval?: unknown;
  agent_todos?: unknown[];
  agent_tasks?: unknown[];
  background_tasks?: unknown[];
  team_members?: unknown[];
  team_messages?: unknown[];
  team_protocols?: unknown[];
};

export type ThreadSummary = {
  thread_id: string;
  created_at?: string;
  updated_at?: string;
  state_updated_at?: string;
  status?: string;
  values?: AgentState;
  interrupts?: Record<string, InterruptView[]>;
};

export type MessageDerivedToolCall = {
  source: "message";
  name: string;
  callId: string;
  namespace: string[];
  input: unknown;
  output?: unknown;
  status: ToolCallDisplayStatus;
  error?: string;
};

export type ToolCallView = AssembledToolCall | MessageDerivedToolCall;

export type InterruptView = {
  id?: string;
  value?: {
    kind?: string;
    tool_name?: string;
    risk_level?: string;
    args?: unknown;
    message?: string;
    allowed_decisions?: string[];
  };
  namespace?: string[];
  ns?: string[];
};
