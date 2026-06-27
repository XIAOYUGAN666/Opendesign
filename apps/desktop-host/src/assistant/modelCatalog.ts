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
    description: "默认通用模型",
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
    ],
  },
  {
    id: "deepseek:deepseek-v4-flash",
    name: "DeepSeek V4 Flash",
    description: "可选 provider smoke",
  },
  {
    id: "deepseek:deepseek-v4-pro",
    name: "DeepSeek V4 Pro",
    description: "手动高能力验证",
  },
] as const;

export type ModelId = (typeof MODEL_OPTIONS)[number]["id"];
export type ReasoningEffort = "none" | "low" | "medium" | "high" | "xhigh" | "max";
export const DEFAULT_MODEL_ID: ModelId = "openai:gpt-5.4-mini-2026-03-17";

export function isModelId(value: unknown): value is ModelId {
  return MODEL_OPTIONS.some((model) => model.id === value);
}

export function modelRunConfig(model: ModelId, reasoning_effort?: ReasoningEffort) {
  return {
    context: {
      model,
      ...(reasoning_effort ? { reasoning_effort } : {}),
    },
  } as const;
}
