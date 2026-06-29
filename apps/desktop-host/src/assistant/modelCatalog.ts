export const MODEL_OPTIONS = [
  {
    id: "openai:gpt-5.4-2026-03-05",
    name: "GPT-5.4",
    description: "复杂工程任务",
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
    description: "通用快速模型",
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
    description: "低成本 smoke",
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
    description: "可选 provider smoke",
    efforts: [
      { id: "high", name: "High" },
      { id: "max", name: "Max" },
    ],
  },
  {
    id: "deepseek:deepseek-v4-pro",
    name: "DeepSeek V4 Pro",
    description: "手动高能力验证",
    efforts: [
      { id: "high", name: "High" },
      { id: "max", name: "Max" },
    ],
  },
] as const;

export type ModelId = (typeof MODEL_OPTIONS)[number]["id"];
export type ReasoningEffort = "none" | "low" | "medium" | "high" | "xhigh" | "max";
export const INITIAL_MODEL_ID: ModelId = "deepseek:deepseek-v4-flash";
export const THREAD_MODEL_KEY = "last_model";
export const THREAD_WEB_SEARCH_KEY = "web_search_enabled";
export const WEB_SEARCH_FEATURE_FLAG = "web_search";

const REASONING_EFFORTS = ["none", "low", "medium", "high", "xhigh", "max"] as const;

export type AgentRunConfigInput = {
  model: ModelId;
  reasoning_effort?: ReasoningEffort;
  webSearchEnabled?: boolean;
};

export type AgentRuntimeContextConfig = {
  model?: ModelId;
  reasoning_effort?: ReasoningEffort;
  feature_flags?: string[];
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isReasoningEffort(value: unknown): value is ReasoningEffort {
  return typeof value === "string" && REASONING_EFFORTS.some((effort) => effort === value);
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

export function agentRunConfig({
  model,
  reasoning_effort,
  webSearchEnabled = false,
}: AgentRunConfigInput) {
  const context = {
    model,
    ...(reasoning_effort ? { reasoning_effort } : {}),
    ...(webSearchEnabled ? { feature_flags: [WEB_SEARCH_FEATURE_FLAG] } : {}),
  };
  const config = {
    context: {
      ...context,
    },
  };
  Object.defineProperty(config, "custom", {
    enumerable: false,
    value: { context },
  });
  return config;
}

export function modelRunConfig(
  model: ModelId,
  reasoning_effort?: ReasoningEffort,
  webSearchEnabled = false,
) {
  return agentRunConfig({ model, reasoning_effort, webSearchEnabled });
}

export function agentRuntimeContextFromRunConfig(
  runConfig: unknown,
): AgentRuntimeContextConfig {
  if (!isRecord(runConfig)) return {};

  const customContext = isRecord(runConfig.custom) && isRecord(runConfig.custom.context)
    ? runConfig.custom.context
    : undefined;
  const directContext = isRecord(runConfig.context) ? runConfig.context : undefined;
  const context = customContext ?? directContext;
  if (!context) return {};

  const featureFlags = Array.isArray(context.feature_flags)
    ? context.feature_flags.filter((flag): flag is string => typeof flag === "string")
    : undefined;

  return {
    ...(isModelId(context.model) ? { model: context.model } : {}),
    ...(isReasoningEffort(context.reasoning_effort)
      ? { reasoning_effort: context.reasoning_effort }
      : {}),
    ...(featureFlags ? { feature_flags: featureFlags } : {}),
  };
}

export function webSearchEnabledFromRunConfig(runConfig: unknown): boolean {
  return (
    agentRuntimeContextFromRunConfig(runConfig).feature_flags?.includes(
      WEB_SEARCH_FEATURE_FLAG,
    ) ?? false
  );
}
