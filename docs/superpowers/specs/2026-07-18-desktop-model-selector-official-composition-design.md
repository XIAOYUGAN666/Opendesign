# Desktop Model Selector Official Composition Design

## Goal

Align the Desktop Host model selector with assistant-ui's official **With search, provider filters + groups** composition while preserving OpenDesign's existing LangGraph `runConfig.custom` integration.

The five allowlisted models and their provider-specific reasoning-effort lists remain unchanged. New tasks default to `DeepSeek V4 Flash` with `High`, so both the trigger and the first run config expose a valid reasoning effort immediately.

## User Experience

- The composer trigger shows the selected provider logo, model name, active reasoning effort, and chevron using the official Model Selector trigger/value composition.
- The popover contains the official search input, multi-select provider filter chips, provider headings, grouped model items, and Thinking row.
- Providers are limited to `OpenAI` and `DeepSeek`; an empty provider-filter selection shows both groups.
- Model search matches model IDs, names, and provider keywords. Provider filters and search compose together.
- Each model row shows only its provider logo and model name. Existing descriptive subtitles are removed.
- The initial selection is `DeepSeek V4 Flash + High`.
- Reasoning effort follows assistant-ui's official sticky rule: unsupported effort values are retained internally, omitted from the current run config, and restored when returning to a model that supports them. The selector does not invent a fallback after an explicit user selection.

## Component Design

- Synchronize the local `model-selector.tsx` registry component with the current official assistant-ui Base UI implementation, including its focus anchor, keyboard navigation, combobox semantics, radiogroup effort control, alignment API, and searchable content behavior.
- Preserve the project's shared button interaction classes as a scoped styling adaptation where they do not change official Model Selector behavior or accessibility.
- Add a local provider-logo component based on assistant-ui's official `logos` registry item for `OpenAILogo`, plus a DeepSeek brand SVG exposed through the same `ReactNode` icon contract.
- Compose `ModelSelector.Root`, `Trigger`, `Content`, `Search`, `List`, `Empty`, `Group`, `Item`, and `Effort` in `ThreadModelSelector`, following the official sample. Use Base UI `ToggleGroup` and `Toggle` for provider chips with the official event-propagation and focus handoff behavior.
- Keep `modelCatalog.ts` as the backend allowlist and reasoning-capability source. Remove display descriptions, but do not change model IDs, names, ordering, or effort lists.

## State and Data Flow

- Initialize the controlled effort state to `high`, which is valid for the default DeepSeek model and every allowlisted OpenAI model.
- Continue resolving the controlled effort through assistant-ui's `resolveModelEffort` before writing `reasoning_effort`.
- Continue sending the existing strict fields through `composer.setRunConfig({ custom: ... })`; do not switch to the AI SDK-specific `config.modelName` transport described by the default Model Selector wrapper.
- Preserve model persistence in `thread.custom.last_model`, Web Search state, operating-system IANA time zone handling, new-thread promotion behavior, and run-config freezing semantics.
- Provider filter state is presentation-only and is not persisted to thread metadata or sent to the Agent Server.

## Accessibility and Interaction

- Retain the official combobox/listbox/radiogroup semantics and keyboard behavior for Arrow keys, Enter, Escape, Tab, Home, and End.
- Provider chips stop Command handling for Enter/Home/End and return vertical-arrow focus to the command input, matching the official sample.
- Search and filters expose accessible English labels consistent with the chosen official reference; provider group names and model names remain brand names.
- Popover layout must remain usable in the compact composer and must not obscure the send control.

## Verification

- Catalog tests verify the unchanged five IDs/order, removed descriptions, provider-specific effort lists, and initial DeepSeek model.
- Thread selector tests verify the new default `High` is visible and included in `runConfig.custom`, history-model restoration still works, model/effort changes preserve Web Search and metadata, and official sticky resolution omits unsupported values.
- Component interaction tests verify search, empty state, OpenAI/DeepSeek chip filtering, grouping, logo/name-only rows, selection, Thinking controls, and keyboard behavior.
- Run the focused Vitest suites, the complete Desktop Host test suite, and `npm run build`.
- Update current architecture/development testing documentation with the user-visible selector behavior and the exact verification commands/results.

## Non-Goals

- No Agent Server model catalog, model factory, middleware, or runtime-context schema changes.
- No new models, providers, descriptions, model routing, provider credentials, or model capability inference.
- No persistence for reasoning effort or provider-filter UI state beyond assistant-ui's in-memory sticky selection.
