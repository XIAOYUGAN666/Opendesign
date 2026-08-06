import * as React from "react";
import { useAui, useAuiState } from "@assistant-ui/react";
import { CheckIcon, ChevronDownIcon, BrainIcon } from "lucide-react";

import { DeepSeekLogo, OpenAILogo } from "@/components/assistant-ui/logos";
import { Button } from "@/components/ui/button";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { cn } from "@/lib/utils";

export type ReasoningEffortOption = {
  id: string;
  name: string;
};

export type ModelOption = {
  id: string;
  name: string;
  description?: string;
  icon?: React.ReactNode;
  disabled?: boolean;
  efforts?: boolean | ReasoningEffortOption[];
};

export const OPENAI_EFFORTS: ReasoningEffortOption[] = [
  { id: "low", name: "Low" },
  { id: "medium", name: "Medium" },
  { id: "high", name: "High" },
  { id: "xhigh", name: "X-High" },
];

export const DEEPSEEK_FLASH_EFFORTS: ReasoningEffortOption[] = [
  { id: "low", name: "Low" },
  { id: "high", name: "High" },
  { id: "max", name: "Max" },
];

export const DEEPSEEK_PRO_EFFORTS: ReasoningEffortOption[] = [
  { id: "high", name: "High" },
  { id: "max", name: "Max" },
];

export const DEEPSEEK_EFFORTS: ReasoningEffortOption[] = DEEPSEEK_FLASH_EFFORTS;

export const DEFAULT_EFFORTS: ReasoningEffortOption[] = DEEPSEEK_FLASH_EFFORTS;

export const DEFAULT_MODELS: ModelOption[] = [
  {
    id: "deepseek:deepseek-v4-flash",
    name: "DeepSeek Flash",
    icon: <DeepSeekLogo />,
    efforts: DEEPSEEK_FLASH_EFFORTS,
  },
  {
    id: "deepseek:deepseek-v4-pro",
    name: "DeepSeek Pro",
    icon: <DeepSeekLogo />,
    efforts: DEEPSEEK_PRO_EFFORTS,
  },
  {
    id: "openai:gpt-5.6-luna",
    name: "GPT-5.6 Luna",
    icon: <OpenAILogo />,
    efforts: OPENAI_EFFORTS,
  },
  {
    id: "openai:gpt-5.4-nano",
    name: "GPT-5.4 Nano",
    icon: <OpenAILogo />,
    efforts: OPENAI_EFFORTS,
  },
];

export type ModelSelectorProps = {
  models?: ModelOption[];
  defaultValue?: string;
  defaultEffort?: string;
  value?: string;
  onValueChange?: (value: string) => void;
  effort?: string;
  onEffortChange?: (effort: string) => void;
  variant?: "outline" | "ghost" | "secondary" | "default";
  size?: "sm" | "default" | "lg" | "xs";
  align?: "start" | "center" | "end";
  className?: string;
};

export function ModelSelector({
  models = DEFAULT_MODELS,
  defaultValue = "deepseek:deepseek-v4-flash",
  defaultEffort = "high",
  value: controlledValue,
  onValueChange,
  effort: controlledEffort,
  onEffortChange,
  variant = "ghost",
  size = "sm",
  align = "start",
  className,
}: ModelSelectorProps) {
  const aui = useAui();
  const [open, setOpen] = React.useState(false);

  // Read current composer custom runConfig if within runtime
  const currentCustomConfig = useAuiState(
    (s) => (s.thread as unknown as { composer?: { runConfig?: { custom?: Record<string, unknown> } } })?.composer?.runConfig?.custom
  );

  const activeModelId =
    controlledValue ??
    (currentCustomConfig?.model as string | undefined) ??
    defaultValue;

  const activeEffortId =
    controlledEffort ??
    (currentCustomConfig?.reasoning_effort as string | undefined) ??
    (currentCustomConfig?.reasoningEffort as string | undefined) ??
    defaultEffort;

  const selectedModel =
    models.find((m) => m.id === activeModelId) ?? models[0];

  const availableEfforts = React.useMemo(() => {
    if (!selectedModel?.efforts) return undefined;
    if (Array.isArray(selectedModel.efforts)) return selectedModel.efforts;
    return DEFAULT_EFFORTS;
  }, [selectedModel]);

  const updateRunConfig = React.useCallback(
    (newModelId: string, newEffortId?: string) => {
      try {
        const composer = aui.thread.composer();
        const currentRunConfig = composer.getState().runConfig;
        composer.setRunConfig({
          ...currentRunConfig,
          custom: {
            ...currentRunConfig?.custom,
            model: newModelId,
            ...(newEffortId ? { reasoning_effort: newEffortId } : {}),
          },
        });
      } catch {
        // Fallback for isolated presentational usage outside provider
      }
    },
    [aui],
  );

  const handleSelectModel = (modelId: string) => {
    onValueChange?.(modelId);
    updateRunConfig(modelId, activeEffortId);
    setOpen(false);
  };

  const handleSelectEffort = (effortId: string) => {
    onEffortChange?.(effortId);
    updateRunConfig(activeModelId, effortId);
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        render={
          <Button
            variant={variant}
            size={size}
            role="combobox"
            aria-expanded={open}
            data-slot="model-selector-trigger"
            className={cn(
              "gap-1.5 font-normal text-muted-foreground hover:text-foreground",
              className,
            )}
          />
        }
      >
        {selectedModel?.icon}
        <span className="truncate">{selectedModel?.name ?? activeModelId}</span>
        <ChevronDownIcon className="size-3.5 opacity-50" />
      </PopoverTrigger>
      <PopoverContent align={align} className="w-[310px] p-0" data-slot="model-selector-content">
        <Command>
          <CommandList>
            <CommandEmpty>未找到对应模型</CommandEmpty>
            <CommandGroup heading="切换模型">
              {models.map((model) => (
                <CommandItem
                  key={model.id}
                  value={model.id}
                  disabled={model.disabled}
                  onSelect={() => handleSelectModel(model.id)}
                  className="flex items-center justify-between"
                >
                  <div className="flex items-center gap-2">
                    {model.icon}
                    <span>{model.name}</span>
                  </div>
                  {activeModelId === model.id && (
                    <CheckIcon className="size-4 text-primary" />
                  )}
                </CommandItem>
              ))}
            </CommandGroup>
          </CommandList>
        </Command>

        {availableEfforts && availableEfforts.length > 0 && (
          <div className="flex items-center justify-between border-t px-3 py-2 text-xs gap-2 overflow-x-auto">
            <div className="flex items-center gap-1.5 text-muted-foreground shrink-0 whitespace-nowrap">
              <BrainIcon className="size-3.5" />
              <span>思考强度</span>
            </div>
            <div className="flex items-center gap-1 bg-muted/60 p-0.5 rounded-lg shrink-0" role="radiogroup">
              {availableEfforts.map((eff) => {
                const isActive = activeEffortId === eff.id;
                return (
                  <button
                    key={eff.id}
                    type="button"
                    role="radio"
                    aria-checked={isActive}
                    onClick={() => handleSelectEffort(eff.id)}
                    className={cn(
                      "px-2 py-0.5 rounded-md text-xs transition-colors cursor-pointer whitespace-nowrap shrink-0",
                      isActive
                        ? "bg-background text-foreground shadow-xs font-medium"
                        : "text-muted-foreground hover:text-foreground",
                    )}
                  >
                    {eff.name}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </PopoverContent>
    </Popover>
  );
}
