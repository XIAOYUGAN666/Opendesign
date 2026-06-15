import type { ModelCatalogResponse } from "./modelSelectorTypes";

export const DEFAULT_MODEL_CATALOG: ModelCatalogResponse = {
  defaultSelection: { mode: "auto" },
  providers: [
    {
      id: "openai",
      displayName: "OpenAI",
      models: [
        {
          id: "openai:gpt-5.5",
          provider: "openai",
          model: "gpt-5.5",
          displayName: "GPT-5.5",
          tags: ["推理", "复杂任务"],
          defaultFor: ["default"],
        },
        {
          id: "openai:gpt-5.4-mini",
          provider: "openai",
          model: "gpt-5.4-mini",
          displayName: "GPT-5.4 Mini",
          tags: ["默认", "快速"],
          defaultFor: ["default"],
        },
        {
          id: "openai:gpt-5.4-nano",
          provider: "openai",
          model: "gpt-5.4-nano",
          displayName: "GPT-5.4 Nano",
          tags: ["快速", "轻量"],
        },
      ],
    },
    {
      id: "deepseek",
      displayName: "DeepSeek",
      models: [
        {
          id: "deepseek:deepseek-v4-pro",
          provider: "deepseek",
          model: "deepseek-v4-pro",
          displayName: "DeepSeek V4 Pro",
          tags: ["推理", "编码"],
        },
        {
          id: "deepseek:deepseek-v4-flash",
          provider: "deepseek",
          model: "deepseek-v4-flash",
          displayName: "DeepSeek V4 Flash",
          tags: ["快速", "成本优化"],
        },
      ],
    },
  ],
};
