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
  createProjectSelectionStore,
  selectionFromRemoteCustom,
  type ProjectDraftSelection,
  type ProjectSelectionStore,
} from "@/lib/projects/project-selection-store";

type ProjectSelectionContextValue = {
  readonly store: ProjectSelectionStore;
  readonly selectableProjectIds: ReadonlySet<string>;
};

const ProjectSelectionContext = createContext<
  ProjectSelectionContextValue | undefined
>(undefined);

export function ProjectSelectionProvider({
  children,
  store: providedStore,
  selectableProjectIds = new Set<string>(),
}: PropsWithChildren<{
  readonly store?: ProjectSelectionStore;
  readonly selectableProjectIds?: ReadonlySet<string>;
}>) {
  const [fallbackStore] = useState(createProjectSelectionStore);
  const store = providedStore ?? fallbackStore;
  useEffect(() => {
    store.invalidateDrafts(selectableProjectIds);
  }, [selectableProjectIds, store]);

  const value = useMemo(
    () => ({ store, selectableProjectIds }),
    [selectableProjectIds, store],
  );
  return createElement(ProjectSelectionContext.Provider, { value }, children);
}

function useProjectSelectionContext() {
  const context = useContext(ProjectSelectionContext);
  if (!context) {
    throw new Error("ProjectSelectionProvider is required");
  }
  return context;
}

export function useProjectSelection() {
  const { store } = useProjectSelectionContext();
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
  const selectProject = useCallback(
    (next: ProjectDraftSelection | null) => store.select(localThreadId, next),
    [localThreadId, store],
  );
  const reset = useCallback(
    () => store.reset(localThreadId),
    [localThreadId, store],
  );

  return useMemo(
    () => ({ localThreadId, selection, selectProject, reset, store }),
    [localThreadId, reset, selectProject, selection, store],
  );
}
