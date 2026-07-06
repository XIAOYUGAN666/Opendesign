import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useAui, useAuiState } from "@assistant-ui/react";
import {
  ModelSelector,
  resolveModelEffort,
} from "@/components/assistant-ui/model-selector";
import type { AssistantClient } from "@assistant-ui/react";
import {
  MODEL_OPTIONS,
  THREAD_MODEL_KEY,
  isModelId,
  modelFromThreadCustom,
  modelRunConfig,
  webSearchEnabledFromRunConfig,
  webSearchEnabledFromThreadCustom,
  type ModelId,
  type ReasoningEffort,
} from "./modelCatalog";

const DEFAULT_REASONING_EFFORT: ReasoningEffort = "medium";
const REASONING_EFFORTS = ["none", "low", "medium", "high", "xhigh", "max"] as const;

type ThreadStatus = "new" | "regular" | "archived" | "deleted" | string;
type AssistantRunConfig = Parameters<
  ReturnType<ReturnType<AssistantClient["thread"]>["composer"]>["setRunConfig"]
>[0];

type ThreadModelItemState = {
  custom?: Record<string, unknown>;
  status?: ThreadStatus;
};

export type ThreadModelSelectorApi = {
  thread(): {
    composer(): {
      setRunConfig(config: AssistantRunConfig): void;
    };
  };
  threads(): {
    item(options: { id: string }): {
      getState(): ThreadModelItemState;
      updateCustom(custom: Record<string, unknown> | undefined): Promise<void> | void;
    };
  };
};

function isReasoningEffort(value: string): value is ReasoningEffort {
  return REASONING_EFFORTS.some((effort) => effort === value);
}

function supportedReasoningEffort(
  modelId: ModelId,
  effort: ReasoningEffort,
): ReasoningEffort | undefined {
  return resolveModelEffort(MODEL_OPTIONS, modelId, effort) as ReasoningEffort | undefined;
}

function toAssistantRunConfig(config: ReturnType<typeof modelRunConfig>): AssistantRunConfig {
  return config as unknown as AssistantRunConfig;
}

function persistThreadModel(
  api: ThreadModelSelectorApi,
  threadId: string | undefined,
  modelId: ModelId,
) {
  if (!threadId) return;

  const item = api.threads().item({ id: threadId });
  const state = item.getState();
  if (state.status === "new" || state.status === "deleted") return;

  const current = state.custom ?? {};
  if (current[THREAD_MODEL_KEY] === modelId) return;
  void item.updateCustom({ ...current, [THREAD_MODEL_KEY]: modelId });
}

export function ThreadModelSelectorView({
  api,
  currentRunConfig,
  threadCustom,
  threadId,
  threadStatus,
}: {
  api: ThreadModelSelectorApi;
  currentRunConfig: unknown;
  threadCustom: Record<string, unknown> | undefined;
  threadId: string | undefined;
  threadStatus: ThreadStatus;
}) {
  const persistedModel = useMemo(
    () => modelFromThreadCustom(threadCustom),
    [threadCustom],
  );
  const [modelId, setModelId] = useState<ModelId>(persistedModel);
  const [reasoningEffort, setReasoningEffort] = useState<ReasoningEffort>(
    DEFAULT_REASONING_EFFORT,
  );
  const previousThreadId = useRef(threadId);
  const previousStatus = useRef(threadStatus);
  const searchEnabled = useMemo(
    () =>
      webSearchEnabledFromRunConfig(currentRunConfig) ||
      webSearchEnabledFromThreadCustom(threadCustom),
    [currentRunConfig, threadCustom],
  );
  // Keep transient run-config inputs fresh without letting runConfig updates
  // re-run the persisted-model restore effect and overwrite local picks.
  const latestReasoningEffort = useRef(reasoningEffort);
  const latestSearchEnabled = useRef(searchEnabled);
  latestReasoningEffort.current = reasoningEffort;
  latestSearchEnabled.current = searchEnabled;

  useEffect(() => {
    setModelId(persistedModel);
    api
      .thread()
      .composer()
      .setRunConfig(
        toAssistantRunConfig(
          modelRunConfig(
            persistedModel,
            supportedReasoningEffort(
              persistedModel,
              latestReasoningEffort.current,
            ),
            latestSearchEnabled.current,
          ),
        ),
      );
  }, [api, persistedModel, threadId]);

  useEffect(() => {
    if (previousThreadId.current !== threadId) {
      previousThreadId.current = threadId;
      previousStatus.current = threadStatus;
      return;
    }

    if (previousStatus.current === "new" && threadStatus !== "new") {
      persistThreadModel(api, threadId, modelId);
    }
    previousStatus.current = threadStatus;
  }, [api, modelId, threadId, threadStatus]);

  const applyModel = useCallback(
    (next: string) => {
      if (!isModelId(next)) return;
      setModelId(next);
      api
        .thread()
        .composer()
        .setRunConfig(
          toAssistantRunConfig(
            modelRunConfig(
              next,
              supportedReasoningEffort(next, reasoningEffort),
              searchEnabled,
            ),
          ),
        );
      persistThreadModel(api, threadId, next);
    },
    [api, reasoningEffort, searchEnabled, threadId],
  );

  const applyReasoningEffort = useCallback(
    (next: string) => {
      if (!isReasoningEffort(next)) return;
      setReasoningEffort(next);
      api
        .thread()
        .composer()
        .setRunConfig(
          toAssistantRunConfig(
            modelRunConfig(
              modelId,
              supportedReasoningEffort(modelId, next),
              searchEnabled,
            ),
          ),
        );
    },
    [api, modelId, searchEnabled],
  );

  return (
    <ModelSelector
      effort={reasoningEffort}
      models={MODEL_OPTIONS}
      onEffortChange={applyReasoningEffort}
      onValueChange={applyModel}
      value={modelId}
      variant="ghost"
      size="sm"
      className="min-w-0 max-w-48"
    />
  );
}

export function ThreadModelSelector() {
  const api = useAui();
  const currentRunConfig = useAuiState((state) => state.composer.runConfig);
  const threadCustom = useAuiState((state) => state.threadListItem.custom);
  const threadId = useAuiState((state) => state.threads.mainThreadId);
  const threadStatus = useAuiState((state) => state.threadListItem.status);

  return (
    <ThreadModelSelectorView
      api={api}
      currentRunConfig={currentRunConfig}
      threadCustom={threadCustom}
      threadId={threadId}
      threadStatus={threadStatus}
    />
  );
}
