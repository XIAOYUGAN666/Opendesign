import type { AssembledToolCall, ToolCallStatus } from "@langchain/react";
import type {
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
  todos?: unknown[];
  pending_attachments?: unknown[];
  attachment_refs?: unknown[];
  mcp_snapshot?: unknown;
  selected_model?: SelectedModel;
  model_trace?: ModelTraceItem[];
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
