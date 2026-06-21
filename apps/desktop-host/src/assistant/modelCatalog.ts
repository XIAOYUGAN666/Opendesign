export const MODEL_OPTIONS = [
  { id: "dynamic", name: "Auto", description: "按任务复杂度自动选择 DeepSeek" },
  { id: "openai:gpt-5.4-2026-03-05", name: "GPT-5.4", description: "复杂工程任务" },
  { id: "openai:gpt-5.4-mini-2026-03-17", name: "GPT-5.4 Mini", description: "通用任务" },
  { id: "openai:gpt-5.4-nano-2026-03-17", name: "GPT-5.4 Nano", description: "快速轻量任务" },
  { id: "deepseek:deepseek-v4-flash", name: "DeepSeek V4 Flash", description: "快速分析" },
  { id: "deepseek:deepseek-v4-pro", name: "DeepSeek V4 Pro", description: "深度推理" },
] as const;

export type ModelId = (typeof MODEL_OPTIONS)[number]["id"];
export const DEFAULT_MODEL_ID: ModelId = "dynamic";

export function isModelId(value: unknown): value is ModelId {
  return MODEL_OPTIONS.some((model) => model.id === value);
}

export function modelRunConfig(modelName: ModelId) {
  return { custom: { context: { modelName } } } as const;
}
