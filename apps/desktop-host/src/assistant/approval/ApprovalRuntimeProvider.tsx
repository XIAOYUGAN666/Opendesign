import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
import { useAuiState } from "@assistant-ui/react";
import {
  useLangChainInterrupts,
  useLangChainStream,
} from "@assistant-ui/react-langchain";
import {
  createApprovalApi,
  type ApprovalApiClient,
} from "./approvalApi";
import type {
  ApprovalDraftDecision,
  ApprovalMode,
  ApprovalThreadState,
  ToolIdentity,
  ToolPolicy,
} from "./types";

type ApprovalRuntime = {
  mode: ApprovalMode;
  defaultMode: ApprovalMode;
  threadState: ApprovalThreadState;
  autoDegraded: boolean;
  hasPendingApprovals: boolean;
  controlsLocked: boolean;
  storeAvailable: boolean;
  isMutating: boolean;
  error?: string;
  drafts: Readonly<Record<string, ApprovalDraftDecision>>;
  setMode(mode: ApprovalMode): Promise<boolean>;
  setToolPolicy(identity: ToolIdentity, policy: ToolPolicy): Promise<void>;
  setDraft(key: string, draft: ApprovalDraftDecision): void;
  clearDrafts(keys: readonly string[]): void;
  refresh(): Promise<void>;
};

const EMPTY_THREAD_STATE: ApprovalThreadState = {
  autoDegraded: false,
  evaluations: [],
  resolutions: [],
  taskGrants: [],
};

const FALLBACK_APPROVAL_RUNTIME: ApprovalRuntime = {
  mode: "auto",
  defaultMode: "auto",
  threadState: EMPTY_THREAD_STATE,
  autoDegraded: false,
  hasPendingApprovals: false,
  controlsLocked: false,
  storeAvailable: false,
  isMutating: false,
  drafts: {},
  setMode: async () => false,
  setToolPolicy: async () => undefined,
  setDraft: () => undefined,
  clearDrafts: () => undefined,
  refresh: async () => undefined,
};

const ApprovalRuntimeContext = createContext<ApprovalRuntime>(
  FALLBACK_APPROVAL_RUNTIME,
);

function stateFor(
  defaultMode: ApprovalMode,
  threadState: ApprovalThreadState,
): ApprovalMode {
  return threadState.taskMode ?? defaultMode;
}

export function ApprovalRuntimeProvider({ children }: PropsWithChildren) {
  const stream = useLangChainStream();
  const threadId = useAuiState((state) => state.threads.mainThreadId);
  const isRunning = useAuiState((state) => state.thread.isRunning);
  const interrupts = useLangChainInterrupts();
  const approvalClient = stream?.client as unknown as ApprovalApiClient | undefined;
  const api = useMemo(
    () => (approvalClient ? createApprovalApi(approvalClient) : undefined),
    [approvalClient],
  );
  const [defaultMode, setDefaultMode] = useState<ApprovalMode>("auto");
  const [threadState, setThreadState] = useState<ApprovalThreadState>(
    EMPTY_THREAD_STATE,
  );
  const [storeAvailable, setStoreAvailable] = useState(true);
  const [isMutating, setIsMutating] = useState(false);
  const [error, setError] = useState<string | undefined>();
  const [draftsByThread, setDraftsByThread] = useState<
    Record<string, Record<string, ApprovalDraftDecision>>
  >({});
  const refreshVersion = useRef(0);
  const bootstrappedClients = useRef(new WeakSet<object>());

  const refresh = useCallback(async () => {
    const version = ++refreshVersion.current;
    if (!api || !approvalClient) {
      setDefaultMode("auto");
      setThreadState(EMPTY_THREAD_STATE);
      setStoreAvailable(false);
      return;
    }

    const defaults = await api.getDefaultMode();
    let nextThreadState = EMPTY_THREAD_STATE;
    if (threadId) {
      try {
        nextThreadState = await api.readApprovalThreadState(threadId);
      } catch {
        nextThreadState = EMPTY_THREAD_STATE;
      }
    }
    if (version !== refreshVersion.current) return;

    setDefaultMode(defaults.mode);
    setThreadState(nextThreadState);
    setStoreAvailable(defaults.available);
    setError(undefined);

    if (
      defaults.available &&
      !defaults.persisted &&
      !bootstrappedClients.current.has(approvalClient)
    ) {
      bootstrappedClients.current.add(approvalClient);
      void api.putDefaultMode("auto").catch(() => {
        setStoreAvailable(false);
        setError("审批偏好暂时无法保存。");
      });
    }
  }, [api, approvalClient, threadId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const hasPendingApprovals = interrupts.length > 0;
  const controlsLocked = isRunning || hasPendingApprovals;
  const mode = stateFor(defaultMode, threadState);
  const draftsThreadKey = threadId ?? "__no_thread__";
  const drafts = draftsByThread[draftsThreadKey] ?? {};

  const setMode = useCallback(
    async (nextMode: ApprovalMode) => {
      if (!api || controlsLocked || isMutating) return false;

      const previousMode = mode;
      setIsMutating(true);
      setError(undefined);
      let taskUpdated = false;
      try {
        if (threadId) {
          await api.putTaskMode(threadId, nextMode);
          taskUpdated = true;
        }
        await api.putDefaultMode(nextMode);
        setDefaultMode(nextMode);
        setThreadState((current) => ({ ...current, taskMode: nextMode }));
        return true;
      } catch {
        if (taskUpdated && threadId) {
          try {
            await api.putTaskMode(threadId, previousMode);
          } catch {
            setError("审批模式未能保存，且恢复任务模式失败。请刷新后重试。");
          }
        }
        await refresh();
        setError((current) => current ?? "审批模式未能保存。请重试。");
        return false;
      } finally {
        setIsMutating(false);
      }
    },
    [api, controlsLocked, isMutating, mode, refresh, threadId],
  );

  const setToolPolicy = useCallback(
    async (identity: ToolIdentity, policy: ToolPolicy) => {
      if (!api) throw new Error("Approval Store is unavailable");
      await api.putToolPolicy(identity, policy);
    },
    [api],
  );

  const setDraft = useCallback((key: string, draft: ApprovalDraftDecision) => {
    setDraftsByThread((current) => ({
      ...current,
      [draftsThreadKey]: { ...current[draftsThreadKey], [key]: draft },
    }));
  }, [draftsThreadKey]);

  const clearDrafts = useCallback((keys: readonly string[]) => {
    setDraftsByThread((current) => {
      const nextForThread = { ...current[draftsThreadKey] };
      for (const key of keys) delete nextForThread[key];
      return { ...current, [draftsThreadKey]: nextForThread };
    });
  }, [draftsThreadKey]);

  const value = useMemo<ApprovalRuntime>(
    () => ({
      mode,
      defaultMode,
      threadState,
      autoDegraded: threadState.autoDegraded,
      hasPendingApprovals,
      controlsLocked,
      storeAvailable,
      isMutating,
      ...(error ? { error } : {}),
      drafts,
      setMode,
      setToolPolicy,
      setDraft,
      clearDrafts,
      refresh,
    }),
    [
      clearDrafts,
      controlsLocked,
      defaultMode,
      drafts,
      error,
      hasPendingApprovals,
      isMutating,
      mode,
      refresh,
      setDraft,
      setMode,
      setToolPolicy,
      storeAvailable,
      threadState,
    ],
  );

  return (
    <ApprovalRuntimeContext.Provider value={value}>
      {children}
    </ApprovalRuntimeContext.Provider>
  );
}

export function useApprovalRuntime(): ApprovalRuntime {
  return useContext(ApprovalRuntimeContext);
}
