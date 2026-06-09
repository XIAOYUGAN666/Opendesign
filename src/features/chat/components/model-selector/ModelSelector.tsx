import { useMemo, useRef, useState } from "react";

import { ModelSelectorDialog } from "./ModelSelectorDialog";
import { ModelSelectorTrigger } from "./ModelSelectorTrigger";
import type {
  ModelCatalogResponse,
  ModelSelection,
  SelectedModel,
} from "./modelSelectorTypes";
import "./model-selector.css";

export type ModelSelectorProps = {
  catalog: ModelCatalogResponse | null;
  disabled: boolean;
  isLoading: boolean;
  onSelect: (selection: ModelSelection) => void;
  selection: ModelSelection;
  selectedModel?: SelectedModel;
  statusLabel?: string;
};

export function ModelSelector({
  catalog,
  disabled,
  isLoading,
  onSelect,
  selection,
  selectedModel,
  statusLabel,
}: ModelSelectorProps) {
  const [isOpen, setIsOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const providers = catalog?.providers ?? [];
  const modelsById = useMemo(
    () =>
      new Map(
        providers.flatMap((provider) =>
          provider.models.map((model) => [model.id, model] as const),
        ),
      ),
    [providers],
  );

  return (
    <>
      <ModelSelectorTrigger
        disabled={disabled}
        isLoading={isLoading}
        modelsById={modelsById}
        onClick={() => setIsOpen(true)}
        buttonRef={triggerRef}
        providersCount={providers.length}
        selection={selection}
        selectedModel={selectedModel}
        statusLabel={statusLabel}
      />
      <ModelSelectorDialog
        emptyReason={catalog?.emptyReason}
        isOpen={isOpen}
        onClose={() => setIsOpen(false)}
        onSelect={onSelect}
        providers={providers}
        returnFocusRef={triggerRef}
        selection={selection}
      />
    </>
  );
}
