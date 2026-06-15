import { Bot, ChevronDown, Loader2 } from "lucide-react";
import type { RefObject } from "react";

import type {
  ModelCatalogItem,
  ModelSelection,
} from "./modelSelectorTypes";

type ModelSelectorTriggerProps = {
  buttonRef?: RefObject<HTMLButtonElement>;
  disabled: boolean;
  isLoading: boolean;
  modelsById: Map<string, ModelCatalogItem>;
  onClick: () => void;
  providersCount: number;
  selection: ModelSelection;
  statusLabel?: string;
};

function selectedModelLabel(
  selection: ModelSelection,
  modelsById: Map<string, ModelCatalogItem>,
): string {
  if (selection.mode === "auto") {
    return "默认模型";
  }
  return modelsById.get(selection.model_id)?.displayName ?? selection.model_id;
}

export function ModelSelectorTrigger({
  buttonRef,
  disabled,
  isLoading,
  modelsById,
  onClick,
  providersCount,
  selection,
  statusLabel,
}: ModelSelectorTriggerProps) {
  const hasModels = providersCount > 0;
  const mainLabel = isLoading
    ? "模型加载中"
    : statusLabel || (hasModels ? selectedModelLabel(selection, modelsById) : "未配置模型");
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
      </span>
      {hasModels && !isLoading ? <ChevronDown size={14} /> : null}
    </button>
  );
}
