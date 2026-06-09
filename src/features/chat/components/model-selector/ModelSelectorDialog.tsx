import { useEffect, useMemo, useRef, useState } from "react";
import type { KeyboardEvent, RefObject } from "react";
import { Check, Search, X } from "lucide-react";

import type {
  ModelCatalogItem,
  ModelProviderGroup,
  ModelSelection,
} from "./modelSelectorTypes";

type AutoOption = {
  id: "auto";
  kind: "auto";
  label: string;
  tags: string[];
};

type ModelOption = {
  id: string;
  kind: "model";
  label: string;
  model: ModelCatalogItem;
  providerId: string;
  providerName: string;
};

type Option = AutoOption | ModelOption;

const FOCUSABLE_SELECTOR =
  'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])';

export type ModelSelectorDialogProps = {
  emptyReason?: string;
  isOpen: boolean;
  onClose: () => void;
  onSelect: (selection: ModelSelection) => void;
  providers: ModelProviderGroup[];
  returnFocusRef?: RefObject<HTMLElement>;
  selection: ModelSelection;
};

function providerLabel(provider: ModelProviderGroup): string {
  return provider.displayName ?? provider.name ?? provider.id;
}

function optionMatches(option: Option, query: string): boolean {
  if (!query) {
    return true;
  }
  const haystack =
    option.kind === "auto"
      ? [option.label, ...option.tags]
      : [
          option.label,
          option.id,
          option.providerId,
          option.providerName,
          option.model.model,
          ...option.model.tags,
          ...(option.model.defaultFor ?? []),
        ];
  return haystack.some((value) => value.toLowerCase().includes(query));
}

function optionSelected(option: Option, selection: ModelSelection): boolean {
  if (option.kind === "auto") {
    return selection.mode === "auto";
  }
  return selection.mode === "manual" && selection.model_id === option.id;
}

function focusableElements(container: HTMLElement): HTMLElement[] {
  return Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)).filter(
    (element) => !element.hasAttribute("aria-hidden"),
  );
}

export function ModelSelectorDialog({
  emptyReason,
  isOpen,
  onClose,
  onSelect,
  providers,
  returnFocusRef,
  selection,
}: ModelSelectorDialogProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const restoreFocusRef = useRef<HTMLElement | null>(null);
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const normalizedQuery = query.trim().toLowerCase();

  const options = useMemo<Option[]>(() => {
    const autoOption: AutoOption = {
      id: "auto",
      kind: "auto",
      label: "自动路由",
      tags: ["推荐", "按任务选择"],
    };
    const modelOptions = providers.flatMap((provider) => {
      const name = providerLabel(provider);
      return provider.models.map((model): ModelOption => {
        return {
          id: model.id,
          kind: "model",
          label: model.displayName,
          model,
          providerId: provider.id,
          providerName: name,
        };
      });
    });
    return [autoOption, ...modelOptions].filter((option) =>
      optionMatches(option, normalizedQuery),
    );
  }, [normalizedQuery, providers]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    restoreFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setQuery("");
    const selectedIndex = options.findIndex((option) => optionSelected(option, selection));
    setActiveIndex(Math.max(0, selectedIndex));
    window.setTimeout(() => searchInputRef.current?.focus(), 0);
    return () => {
      const restoredElement = restoreFocusRef.current;
      const fallbackElement = returnFocusRef?.current;
      const element =
        restoredElement && restoredElement !== document.body && document.contains(restoredElement)
          ? restoredElement
          : fallbackElement;
      restoreFocusRef.current = null;
      if (element && document.contains(element)) {
        element.focus();
      }
    };
    // Only reset when dialog opens; options changes from typing are handled in onChange.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen]);

  if (!isOpen) {
    return null;
  }

  function choose(option: Option): void {
    if (option.kind === "auto") {
      onSelect({ mode: "auto" });
    } else {
      onSelect({ mode: "manual", model_id: option.id });
    }
    onClose();
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>): void {
    if (event.key === "Escape") {
      event.preventDefault();
      onClose();
      return;
    }
    if (event.key === "Tab") {
      const focusable = dialogRef.current ? focusableElements(dialogRef.current) : [];
      if (focusable.length === 0) {
        event.preventDefault();
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
        return;
      }
      if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
      return;
    }
    if (options.length === 0) {
      return;
    }
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex((current) => (current + 1) % options.length);
      return;
    }
    if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex((current) => (current - 1 + options.length) % options.length);
      return;
    }
    if (event.key === "Enter") {
      event.preventDefault();
      choose(options[activeIndex] ?? options[0]);
    }
  }

  function renderOption(option: Option, index: number) {
    const checked = optionSelected(option, selection);
    const tags = option.kind === "auto" ? option.tags : option.model.tags;
    return (
      <button
        key={option.id}
        type="button"
        role="option"
        aria-selected={checked}
        className={`model-selector-option ${index === activeIndex ? "is-active" : ""}`}
        onMouseEnter={() => setActiveIndex(index)}
        onClick={() => choose(option)}
      >
        <span className="model-selector-option-copy">
          <strong>{option.label}</strong>
          {option.kind === "model" ? <small>{option.providerName}</small> : null}
        </span>
        <span className="model-selector-tags">
          {tags.map((tag) => (
            <em key={tag}>{tag}</em>
          ))}
        </span>
        <span className="model-selector-check" aria-hidden="true">
          {checked ? <Check size={16} /> : null}
        </span>
      </button>
    );
  }

  const autoOption = options.find((option): option is AutoOption => option.kind === "auto");
  const modelOptions = options.filter((option): option is ModelOption => option.kind === "model");

  return (
    <div className="model-selector-backdrop" onMouseDown={onClose}>
      <div
        ref={dialogRef}
        className="model-selector-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="选择模型"
        onKeyDown={onKeyDown}
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="model-selector-search">
          <Search size={16} />
          <input
            ref={searchInputRef}
            autoFocus
            aria-label="搜索模型"
            role="searchbox"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
              setActiveIndex(0);
            }}
            placeholder="搜索模型"
          />
          <button type="button" aria-label="关闭模型选择" onClick={onClose}>
            <X size={16} />
          </button>
        </div>
        {providers.length === 0 ? (
          <div className="model-selector-empty" role="status">
            未检测到可用模型，请配置 OPENAI_API_KEY 或 DEEPSEEK_API_KEY。
            {emptyReason ? <span>{emptyReason}</span> : null}
          </div>
        ) : options.length === 0 ? (
          <div className="model-selector-empty" role="status">
            没有匹配的模型
          </div>
        ) : (
          <div className="model-selector-list" role="listbox" aria-label="可选模型">
            {autoOption ? renderOption(autoOption, options.indexOf(autoOption)) : null}
            {providers.map((provider) => {
              const name = providerLabel(provider);
              const providerOptions = modelOptions.filter(
                (option) => option.providerId === provider.id,
              );
              if (providerOptions.length === 0) {
                return null;
              }
              return (
                <div
                  key={provider.id}
                  className="model-selector-group"
                  role="group"
                  aria-label={name}
                >
                  <div className="model-selector-group-label">{name}</div>
                  {providerOptions.map((option) => renderOption(option, options.indexOf(option)))}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
