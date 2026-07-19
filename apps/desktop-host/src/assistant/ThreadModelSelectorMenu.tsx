import { useState, type KeyboardEvent, type ReactNode } from "react";
import { ToggleGroup } from "@base-ui/react/toggle-group";
import { Toggle } from "@base-ui/react/toggle";
import {
  ModelSelector,
  type ModelOption,
} from "@/components/assistant-ui/model-selector";
import {
  DeepSeekLogo,
  OpenAILogo,
} from "@/components/assistant-ui/logos";
import { cn } from "@/lib/utils";
import {
  MODEL_OPTIONS,
  type ModelId,
  type ReasoningEffort,
} from "./modelCatalog";

type ModelProvider = "openai" | "deepseek";

const PROVIDERS: Record<ModelProvider, { name: string; icon: ReactNode }> = {
  openai: {
    name: "OpenAI",
    icon: <OpenAILogo data-provider-logo="openai" />,
  },
  deepseek: {
    name: "DeepSeek",
    icon: <DeepSeekLogo data-provider-logo="deepseek" />,
  },
};

const PROVIDER_ORDER: readonly ModelProvider[] = ["openai", "deepseek"];

function providerOf(modelId: ModelId): ModelProvider {
  return modelId.startsWith("openai:") ? "openai" : "deepseek";
}

const MODEL_SELECTOR_MODELS: readonly ModelOption[] = MODEL_OPTIONS.map(
  (model) => {
    const provider = providerOf(model.id);
    return {
      ...model,
      icon: PROVIDERS[provider].icon,
      keywords: [PROVIDERS[provider].name],
    };
  },
);

const MODEL_GROUPS = PROVIDER_ORDER.map((provider) => ({
  provider,
  name: PROVIDERS[provider].name,
  models: MODEL_SELECTOR_MODELS.filter(
    (model) => providerOf(model.id as ModelId) === provider,
  ),
}));

export type ThreadModelSelectorMenuProps = {
  value: ModelId;
  effort: ReasoningEffort;
  disabled?: boolean;
  onValueChange(value: string): void;
  onEffortChange(effort: string): void;
};

export function ThreadModelSelectorMenu({
  value,
  effort,
  disabled = false,
  onValueChange,
  onEffortChange,
}: ThreadModelSelectorMenuProps) {
  const [providerFilter, setProviderFilter] = useState<ReadonlySet<ModelProvider>>(
    new Set(),
  );
  const visibleGroups = MODEL_GROUPS.filter(
    ({ provider }) =>
      providerFilter.size === 0 || providerFilter.has(provider),
  );

  const handleFilterKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (
      event.key === "Enter" ||
      event.key === "Home" ||
      event.key === "End"
    ) {
      event.stopPropagation();
    }
    if (event.key === "ArrowUp" || event.key === "ArrowDown") {
      event.currentTarget
        .closest("[cmdk-root]")
        ?.querySelector<HTMLInputElement>("[cmdk-input]")
        ?.focus();
    }
  };

  return (
    <ModelSelector.Root
      models={MODEL_SELECTOR_MODELS}
      value={value}
      onValueChange={onValueChange}
      effort={effort}
      onEffortChange={onEffortChange}
    >
      <ModelSelector.Trigger
        disabled={disabled}
        size="sm"
        className="min-w-0 max-w-[min(14rem,100%)]"
      />
      <ModelSelector.Content align="end">
        <ModelSelector.Search placeholder="Search models..." />
        <ToggleGroup
          multiple
          value={[...providerFilter]}
          onValueChange={(next) =>
            setProviderFilter(new Set(next as ModelProvider[]))
          }
          aria-label="Filter by provider"
          className="flex flex-wrap gap-1 border-b px-3 py-2"
          onKeyDown={handleFilterKeyDown}
        >
          {PROVIDER_ORDER.map((provider) => (
            <Toggle
              key={provider}
              value={provider}
              className={cn(
                "rounded-full border px-2 py-0.5 text-xs transition-colors",
                "text-muted-foreground hover:text-foreground",
                "data-pressed:bg-accent data-pressed:text-accent-foreground data-pressed:border-transparent",
              )}
            >
              {PROVIDERS[provider].name}
            </Toggle>
          ))}
        </ToggleGroup>
        <ModelSelector.List>
          <ModelSelector.Empty />
          {visibleGroups.map(({ provider, name, models }) => (
            <ModelSelector.Group key={provider} heading={name}>
              {models.map((model) => (
                <ModelSelector.Item key={model.id} model={model} />
              ))}
            </ModelSelector.Group>
          ))}
        </ModelSelector.List>
        <ModelSelector.Effort label="Thinking" />
      </ModelSelector.Content>
    </ModelSelector.Root>
  );
}
