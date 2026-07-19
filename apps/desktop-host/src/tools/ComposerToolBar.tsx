import { useCallback, useEffect, useMemo, useState } from "react";
import { useAui, useAuiState } from "@assistant-ui/react";
import type { AssistantClient } from "@assistant-ui/react";
import { SearchIcon } from "lucide-react";
import {
  INITIAL_MODEL_ID,
  THREAD_WEB_SEARCH_KEY,
  agentRuntimeContextFromRunConfig,
  modelFromThreadCustom,
  modelRunConfig,
  webSearchEnabledFromRunConfig,
  webSearchEnabledFromThreadCustom,
} from "@/assistant/modelCatalog";
import { buttonInteractionClasses } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { ApprovalModeSelector } from "@/assistant/approval/ApprovalModeSelector";
import { useApprovalRuntime } from "@/assistant/approval/ApprovalRuntimeProvider";

type ThreadStatus = "new" | "regular" | "archived" | "deleted" | string;
type AssistantRunConfig = Parameters<
  ReturnType<ReturnType<AssistantClient["thread"]>["composer"]>["setRunConfig"]
>[0];

type ThreadToolBarItemState = {
  custom?: Record<string, unknown>;
  status?: ThreadStatus;
};

export type ComposerToolBarApi = {
  thread(): {
    composer(): {
      setRunConfig(config: AssistantRunConfig): void;
    };
  };
  threads(): {
    item(options: { id: string }): {
      getState(): ThreadToolBarItemState;
      updateCustom(custom: Record<string, unknown> | undefined): Promise<void> | void;
    };
  };
};

type ComposerToolBarProps = {
  className?: string;
};

function toAssistantRunConfig(config: ReturnType<typeof modelRunConfig>): AssistantRunConfig {
  return config as unknown as AssistantRunConfig;
}

function persistThreadWebSearch(
  api: ComposerToolBarApi,
  threadId: string | undefined,
  enabled: boolean,
) {
  if (!threadId) return;

  const item = api.threads().item({ id: threadId });
  const state = item.getState();
  if (state.status === "new" || state.status === "deleted") return;

  const current = state.custom ?? {};
  if (current[THREAD_WEB_SEARCH_KEY] === enabled) return;
  void item.updateCustom({ ...current, [THREAD_WEB_SEARCH_KEY]: enabled });
}

export function ComposerToolBarView({
  api,
  className,
  currentRunConfig,
  threadCustom,
  threadId,
  threadStatus,
  controlsLocked = false,
}: ComposerToolBarProps & {
  api: ComposerToolBarApi;
  currentRunConfig: unknown;
  threadCustom: Record<string, unknown> | undefined;
  threadId: string | undefined;
  threadStatus: ThreadStatus;
  controlsLocked?: boolean;
}) {
  const restoredEnabled = useMemo(
    () =>
      webSearchEnabledFromRunConfig(currentRunConfig) ||
      webSearchEnabledFromThreadCustom(threadCustom),
    [currentRunConfig, threadCustom],
  );
  const [enabled, setEnabled] = useState(restoredEnabled);

  useEffect(() => {
    setEnabled(restoredEnabled);
  }, [restoredEnabled, threadId, threadStatus]);

  const applySearch = useCallback(
    (nextEnabled: boolean) => {
      const context = agentRuntimeContextFromRunConfig(currentRunConfig);
      const model = context.model ?? modelFromThreadCustom(threadCustom) ?? INITIAL_MODEL_ID;
      api
        .thread()
        .composer()
        .setRunConfig(
          toAssistantRunConfig(
            modelRunConfig(
              model,
              context.reasoning_effort,
              nextEnabled,
              context.approval_mode,
            ),
          ),
        );
      setEnabled(nextEnabled);
      persistThreadWebSearch(api, threadId, nextEnabled);
    },
    [api, currentRunConfig, threadCustom, threadId],
  );

  return (
    <div
      data-slot="composer-tool-bar"
      className={cn("flex min-h-7 min-w-0 items-center gap-1.5", className)}
    >
      <ApprovalModeSelector />
      <button
        aria-label={enabled ? "关闭搜索" : "搜索"}
        aria-pressed={enabled}
        title={enabled ? "关闭搜索" : "搜索"}
        type="button"
        disabled={controlsLocked}
        onClick={() => applySearch(!enabled)}
        className={cn(
          buttonInteractionClasses,
          "inline-flex size-7 shrink-0 items-center justify-center rounded-md text-muted-foreground hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          enabled && "bg-accent text-accent-foreground",
        )}
      >
        <SearchIcon className="size-4" aria-hidden="true" />
      </button>
    </div>
  );
}

export function ComposerToolBar({ className }: ComposerToolBarProps) {
  const api = useAui();
  const currentRunConfig = useAuiState((state) => state.composer.runConfig);
  const threadCustom = useAuiState((state) => state.threadListItem.custom);
  const threadId = useAuiState((state) => state.threads.mainThreadId);
  const threadStatus = useAuiState((state) => state.threadListItem.status);
  const { controlsLocked } = useApprovalRuntime();

  return (
    <ComposerToolBarView
      api={api}
      className={className}
      currentRunConfig={currentRunConfig}
      threadCustom={threadCustom}
      threadId={threadId}
      threadStatus={threadStatus}
      controlsLocked={controlsLocked}
    />
  );
}
