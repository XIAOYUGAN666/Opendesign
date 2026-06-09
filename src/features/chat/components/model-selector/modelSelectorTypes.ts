export type ModelSelection = { mode: "auto" } | { mode: "manual"; model_id: string };

export type ModelCatalogItem = {
  id: string;
  provider: string;
  model: string;
  displayName: string;
  tags: string[];
  defaultFor?: string[];
};

export type ModelProviderGroup = {
  id: string;
  name?: string;
  displayName?: string;
  models: ModelCatalogItem[];
};

export type ModelCatalogResponse = {
  defaultSelection: ModelSelection | null;
  providers: ModelProviderGroup[];
  emptyReason?: string;
};

export type SelectedModel = {
  id: string;
  provider: string | null;
  model: string;
  reason: string;
};

export type ModelTraceItem = SelectedModel & {
  status: "success" | "error" | string;
  error?: string;
};

export function normalizeModelSelection(value: unknown): ModelSelection {
  if (!value || typeof value !== "object") {
    return { mode: "auto" };
  }
  const raw = value as { mode?: unknown; model_id?: unknown };
  if (raw.mode !== "manual") {
    return { mode: "auto" };
  }
  const modelId = typeof raw.model_id === "string" ? raw.model_id.trim() : "";
  return modelId ? { mode: "manual", model_id: modelId } : { mode: "auto" };
}
