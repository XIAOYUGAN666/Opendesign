import { Bot, ChevronDown, Loader2 } from "lucide-react";
import type { RefObject } from "react";

import type {
  ModelCatalogItem,
  ModelSelection,
  SelectedModel,
} from "./modelSelectorTypes";

type ModelSelectorTriggerProps = {
  buttonRef?: RefObject<HTMLButtonElement>;
  disabled: boolean;
  isLoading: boolean;
  modelsById: Map<string, ModelCatalogItem>;
  onClick: () => void;
  providersCount: number;
  selection: ModelSelection;
  selectedModel?: SelectedModel;
  statusLabel?: string;
};

function selectedModelLabel(
  selection: ModelSelection,
  modelsById: Map<string, ModelCatalogItem>,
): string {
  if (selection.mode === "auto") {
    return "自动路由";
  }
  return modelsById.get(selection.model_id)?.displayName ?? selection.model_id;
}

function actualModelLabel(
  selectedModel: SelectedModel | undefined,
  modelsById: Map<string, ModelCatalogItem>,
): string {
  if (!selectedModel) {
    return "";
  }
  return modelsById.get(selectedModel.id)?.displayName ?? selectedModel.model;
}

export function ModelSelectorTrigger({
  buttonRef,
  disabled,
  isLoading,
  modelsById,
  onClick,
  providersCount,
  selection,
  selectedModel,
  statusLabel,
}: ModelSelectorTriggerProps) {
  const hasModels = providersCount > 0;
  const mainLabel = isLoading
    ? "模型加载中"
    : statusLabel || (hasModels ? selectedModelLabel(selection, modelsById) : "未配置模型");
  const secondaryLabel =
    selection.mode === "auto" && selectedModel ? `实际：${actualModelLabel(selectedModel, modelsById)}` : "";
  const isDisabled = disabled || isLoading || !hasModels;

  return (
    <button
      ref={buttonRef}
      type="button"
      className="assistant-selector-pill model-selector-trigger"
      data-testid="assistant-selector-pill"
      aria-label={`模型选择：${mainLabel}`}
      disabled={isDisabled}
      title={mainLabel}
      onClick={onClick}
    >
      {isLoading ? <Loader2 size={16} className="assistant-spin" /> : <Bot size={16} />}
      <span className="model-selector-trigger-text">
        <span>{mainLabel}</span>
        {secondaryLabel ? <strong>{secondaryLabel}</strong> : null}
      </span>
      {hasModels && !isLoading ? <ChevronDown size={14} /> : null}
    </button>
  );
}
