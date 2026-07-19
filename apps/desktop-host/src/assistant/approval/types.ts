export const APPROVAL_MODES = ["manual", "auto", "skip"] as const;
export type ApprovalMode = (typeof APPROVAL_MODES)[number];

export const TOOL_POLICIES = ["always_allow", "ask", "block"] as const;
export type ToolPolicy = (typeof TOOL_POLICIES)[number];

export const APPROVAL_OUTCOMES = [
  "auto_allow",
  "auto_deny",
  "human_required",
  "blocked",
] as const;
export type ApprovalOutcome = (typeof APPROVAL_OUTCOMES)[number];

export const TOOL_RISKS = [
  "read_only",
  "write",
  "destructive",
  "unknown",
] as const;
export type ToolRisk = (typeof TOOL_RISKS)[number];

export type ToolIdentity = {
  connectorInstanceId: string;
  toolName: string;
};

export type ApprovalEvaluation = {
  tool_call_id: string;
  connector_instance_id: string;
  tool_name: string;
  adapter_tool_name: string;
  mode: ApprovalMode;
  outcome: ApprovalOutcome;
  source: string;
  risk: ToolRisk;
  risk_codes: string[];
  reason: string;
  reserved_action: boolean;
};

export type HumanApprovalResolution = {
  tool_call_id: string;
  decision: "approve" | "reject";
};

export type TaskApprovalGrant = {
  connector_instance_id: string;
  tool_name: string;
  granted_at?: string;
};

export type ApprovalScopeAction =
  | "deny"
  | "allow_once"
  | "allow_task"
  | "allow_all";

export type ApprovalDraftDecision = {
  action: ApprovalScopeAction;
  decision: { type: "approve" } | { type: "reject" };
  scopeWrite: "none" | "saving_store" | "store_saved" | "error";
  error?: string;
};

export type ApprovalThreadState = {
  taskMode?: ApprovalMode;
  activeRunMode?: ApprovalMode;
  autoDegraded: boolean;
  evaluations: readonly ApprovalEvaluation[];
  resolutions: readonly HumanApprovalResolution[];
  taskGrants: readonly TaskApprovalGrant[];
};

export function isApprovalMode(value: unknown): value is ApprovalMode {
  return typeof value === "string" && APPROVAL_MODES.includes(value as ApprovalMode);
}

export function isToolPolicy(value: unknown): value is ToolPolicy {
  return typeof value === "string" && TOOL_POLICIES.includes(value as ToolPolicy);
}

export function isApprovalOutcome(value: unknown): value is ApprovalOutcome {
  return (
    typeof value === "string" &&
    APPROVAL_OUTCOMES.includes(value as ApprovalOutcome)
  );
}

export function isToolRisk(value: unknown): value is ToolRisk {
  return typeof value === "string" && TOOL_RISKS.includes(value as ToolRisk);
}
