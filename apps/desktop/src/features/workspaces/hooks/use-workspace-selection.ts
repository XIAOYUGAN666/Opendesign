"use client";

import {
  createContext,
  useCallback,
  useState,
  useContext,
  useEffect,
  useMemo,
  useSyncExternalStore,
  createElement,
  type PropsWithChildren,
} from "react";
import { useAuiState } from "@assistant-ui/react";

import {
  createWorkspaceSelectionStore,
  selectionFromRemoteCustom,
  type WorkspaceDraftSelection,
  type WorkspaceSelectionStore,
} from "@/features/workspaces/workspace-selection-store";

type WorkspaceSelectionContextValue = {
  readonly store: WorkspaceSelectionStore;
  readonly selectableWorkspaceIds: ReadonlySet<string>;
};

const WorkspaceSelectionContext = createContext<
  WorkspaceSelectionContextValue | undefined
>(undefined);

export function WorkspaceSelectionProvider({
  children,
  store: providedStore,
  selectableWorkspaceIds = new Set<string>(),
}: PropsWithChildren<{
  readonly store?: WorkspaceSelectionStore;
  readonly selectableWorkspaceIds?: ReadonlySet<string>;
}>) {
  const [fallbackStore] = useState(createWorkspaceSelectionStore);
  const store = providedStore ?? fallbackStore;
  useEffect(() => {
    store.invalidateDrafts(selectableWorkspaceIds);
  }, [selectableWorkspaceIds, store]);

  const value = useMemo(
    () => ({ store, selectableWorkspaceIds }),
    [selectableWorkspaceIds, store],
  );
  return createElement(WorkspaceSelectionContext.Provider, { value }, children);
}

function useWorkspaceSelectionContext() {
  const context = useContext(WorkspaceSelectionContext);
  if (!context) {
    throw new Error("WorkspaceSelectionProvider is required");
  }
  return context;
}

export function useWorkspaceSelection() {
  const { store } = useWorkspaceSelectionContext();
  const activeThread = useAuiState(
    (state) =>
      state.threadListItem ??
      state.threads?.threadItems?.find(
        (thread) => thread.id === state.threads?.mainThreadId,
      ),
  );
  const localThreadId = activeThread?.id ?? "new-thread";
  const remoteBinding = selectionFromRemoteCustom(activeThread?.custom);

  useEffect(() => {
    if (activeThread?.remoteId && remoteBinding) {
      store.bindRemote(activeThread.id, activeThread.remoteId, remoteBinding);
    }
  }, [activeThread, remoteBinding, store]);

  const getSnapshot = useCallback(
    () => store.getForInitialize(localThreadId),
    [localThreadId, store],
  );
  const selection = useSyncExternalStore(
    store.subscribe.bind(store),
    getSnapshot,
    () => null,
  );
  const selectWorkspace = useCallback(
    (next: WorkspaceDraftSelection | null) => store.select(localThreadId, next),
    [localThreadId, store],
  );
  const reset = useCallback(
    () => store.reset(localThreadId),
    [localThreadId, store],
  );

  return useMemo(
    () => ({ localThreadId, selection, selectWorkspace, reset, store }),
    [localThreadId, reset, selectWorkspace, selection, store],
  );
}
