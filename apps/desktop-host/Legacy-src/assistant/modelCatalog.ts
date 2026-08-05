export const MODEL_OPTIONS = [
  {
    id: "openai:gpt-5.4-2026-03-05",
    name: "GPT-5.4",
    efforts: [
      { id: "none", name: "None" },
      { id: "low", name: "Low" },
      { id: "medium", name: "Medium" },
      { id: "high", name: "High" },
      { id: "xhigh", name: "XHigh" },
    ],
  },
  {
    id: "openai:gpt-5.4-mini-2026-03-17",
    name: "GPT-5.4 Mini",
    efforts: [
      { id: "none", name: "None" },
      { id: "low", name: "Low" },
      { id: "medium", name: "Medium" },
      { id: "high", name: "High" },
      { id: "xhigh", name: "XHigh" },
    ],
  },
  {
    id: "openai:gpt-5.4-nano-2026-03-17",
    name: "GPT-5.4 Nano",
    efforts: [
      { id: "none", name: "None" },
      { id: "low", name: "Low" },
      { id: "medium", name: "Medium" },
      { id: "high", name: "High" },
      { id: "xhigh", name: "XHigh" },
    ],
  },
  {
    id: "deepseek:deepseek-v4-flash",
    name: "DeepSeek V4 Flash",
    efforts: [
      { id: "high", name: "High" },
      { id: "max", name: "Max" },
    ],
  },
  {
    id: "deepseek:deepseek-v4-pro",
    name: "DeepSeek V4 Pro",
    efforts: [
      { id: "high", name: "High" },
      { id: "max", name: "Max" },
    ],
  },
] as const;

export type ModelId = (typeof MODEL_OPTIONS)[number]["id"];
export type ReasoningEffort = "none" | "low" | "medium" | "high" | "xhigh" | "max";
export type ApprovalMode = "manual" | "auto" | "skip";
export const INITIAL_MODEL_ID: ModelId = "deepseek:deepseek-v4-flash";
export const THREAD_MODEL_KEY = "last_model";
export const THREAD_WEB_SEARCH_KEY = "web_search_enabled";

const REASONING_EFFORTS = ["none", "low", "medium", "high", "xhigh", "max"] as const;

export type AgentRunConfigInput = {
  model: ModelId;
  reasoning_effort?: ReasoningEffort;
  webSearchEnabled?: boolean;
  approvalMode?: ApprovalMode;
};

export type AgentRuntimeContextConfig = {
  model?: ModelId;
  reasoning_effort?: ReasoningEffort;
  web_search_enabled?: boolean;
  user_time_zone?: string;
  approval_mode?: ApprovalMode;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isReasoningEffort(value: unknown): value is ReasoningEffort {
  return typeof value === "string" && REASONING_EFFORTS.some((effort) => effort === value);
}

function isApprovalMode(value: unknown): value is ApprovalMode {
  return value === "manual" || value === "auto" || value === "skip";
}

export function isModelId(value: unknown): value is ModelId {
  return MODEL_OPTIONS.some((model) => model.id === value);
}

export function modelFromThreadCustom(custom: Record<string, unknown> | undefined): ModelId {
  const value = custom?.[THREAD_MODEL_KEY];
  return isModelId(value) ? value : INITIAL_MODEL_ID;
}

export function webSearchEnabledFromThreadCustom(
  custom: Record<string, unknown> | undefined,
): boolean {
  return custom?.[THREAD_WEB_SEARCH_KEY] === true;
}

export function userTimeZoneFromOperatingSystem(): string | undefined {
  const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  return typeof timeZone === "string" && timeZone.length > 0 ? timeZone : undefined;
}

export function agentRunConfig({
  model,
  reasoning_effort,
  webSearchEnabled = false,
  approvalMode,
}: AgentRunConfigInput) {
  const userTimeZone = userTimeZoneFromOperatingSystem();
  const custom = {
    model,
    ...(reasoning_effort ? { reasoning_effort } : {}),
    ...(webSearchEnabled ? { web_search_enabled: true } : {}),
    ...(approvalMode ? { approval_mode: approvalMode } : {}),
    ...(userTimeZone ? { user_time_zone: userTimeZone } : {}),
  };
  return { custom };
}

export function modelRunConfig(
  model: ModelId,
  reasoning_effort?: ReasoningEffort,
  webSearchEnabled = false,
  approvalMode?: ApprovalMode,
) {
  return agentRunConfig({ model, reasoning_effort, webSearchEnabled, approvalMode });
}

export function agentRuntimeContextFromRunConfig(
  runConfig: unknown,
): AgentRuntimeContextConfig {
  if (!isRecord(runConfig)) return {};

  const custom = isRecord(runConfig.custom) ? runConfig.custom : undefined;
  if (!custom) return {};

  return {
    ...(isModelId(custom.model) ? { model: custom.model } : {}),
    ...(isReasoningEffort(custom.reasoning_effort)
      ? { reasoning_effort: custom.reasoning_effort }
      : {}),
    ...(typeof custom.web_search_enabled === "boolean"
      ? { web_search_enabled: custom.web_search_enabled }
      : {}),
    ...(typeof custom.user_time_zone === "string"
      ? { user_time_zone: custom.user_time_zone }
      : {}),
    ...(isApprovalMode(custom.approval_mode)
      ? { approval_mode: custom.approval_mode }
      : {}),
  };
}

export function webSearchEnabledFromRunConfig(runConfig: unknown): boolean {
  return agentRuntimeContextFromRunConfig(runConfig).web_search_enabled === true;
}
