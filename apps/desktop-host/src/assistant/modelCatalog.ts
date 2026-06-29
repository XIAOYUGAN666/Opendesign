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

export function isModelId(value: unknown): value is ModelId {
  return MODEL_OPTIONS.some((model) => model.id === value);
}

export function modelRunConfig(model: ModelId, reasoning_effort?: ReasoningEffort) {
  const context = {
    model,
    ...(reasoning_effort ? { reasoning_effort } : {}),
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
