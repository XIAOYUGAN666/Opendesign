import { ChevronDown } from "lucide-react";

import agentIcon from "../../../../assets/opendesign-agent-icon.png";

const MODEL_OPTIONS = [
  { id: "openai:gpt-5.4-nano", label: "GPT-5.4 Nano" },
  { id: "openai:gpt-5.4-mini", label: "GPT-5.4 Mini" },
  { id: "openai:gpt-5.4", label: "GPT-5.4" },
] as const;

export function ModelSelector() {
  return (
    <label className="opendesign-model-selector">
      <span className="assistant-sr-only">模型选择</span>
      <img className="opendesign-model-selector__icon" src={agentIcon} alt="" />
      <select aria-label="模型选择" defaultValue={MODEL_OPTIONS[0].id}>
        {MODEL_OPTIONS.map((model) => (
          <option key={model.id} value={model.id}>
            {model.label}
          </option>
        ))}
      </select>
      <ChevronDown aria-hidden="true" size={14} />
    </label>
  );
}
