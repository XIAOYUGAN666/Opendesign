import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useAui, useAuiState } from "@assistant-ui/react";
import { ModelSelector } from "@/components/assistant-ui/model-selector";
import {
  DEFAULT_MODEL_ID,
  MODEL_OPTIONS,
  isModelId,
  modelRunConfig,
  type ModelId,
} from "./modelCatalog";

const THREAD_MODEL_KEY = "last_model";

type ThreadStatus = "new" | "regular" | "archived" | "deleted" | string;

type ThreadModelItemState = {
  custom?: Record<string, unknown>;
  status?: ThreadStatus;
};

export type ThreadModelSelectorApi = {
  thread(): {
    composer(): {
      setRunConfig(config: ReturnType<typeof modelRunConfig>): void;
    };
  };
  threads(): {
    item(options: { id: string }): {
      getState(): ThreadModelItemState;
      updateCustom(custom: Record<string, unknown> | undefined): Promise<void> | void;
    };
  };
};

function modelFromThreadCustom(custom: Record<string, unknown> | undefined): ModelId {
  const value = custom?.[THREAD_MODEL_KEY];
  return isModelId(value) ? value : DEFAULT_MODEL_ID;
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
  threadCustom,
  threadId,
  threadStatus,
}: {
  api: ThreadModelSelectorApi;
  threadCustom: Record<string, unknown> | undefined;
  threadId: string | undefined;
  threadStatus: ThreadStatus;
}) {
  const persistedModel = useMemo(
    () => modelFromThreadCustom(threadCustom),
    [threadCustom],
  );
  const [modelId, setModelId] = useState<ModelId>(persistedModel);
  const previousThreadId = useRef(threadId);
  const previousStatus = useRef(threadStatus);

  useEffect(() => {
    setModelId(persistedModel);
    api.thread().composer().setRunConfig(modelRunConfig(persistedModel));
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
      api.thread().composer().setRunConfig(modelRunConfig(next));
      persistThreadModel(api, threadId, next);
    },
    [api, threadId],
  );

  return (
    <ModelSelector
      models={MODEL_OPTIONS}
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
  const threadCustom = useAuiState((state) => state.threadListItem.custom);
  const threadId = useAuiState((state) => state.threads.mainThreadId);
  const threadStatus = useAuiState((state) => state.threadListItem.status);

  return (
    <ThreadModelSelectorView
      api={api}
      threadCustom={threadCustom}
      threadId={threadId}
      threadStatus={threadStatus}
    />
  );
}
