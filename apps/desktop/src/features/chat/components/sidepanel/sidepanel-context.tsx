"use client";
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
import {
  readPersistedSidePanelVisibility,
  writePersistedSidePanelVisibility,
} from "@/features/chat/sidepanel-visibility-preference";
export type PanelOwner = {
  connectionKey: string;
  threadId: string;
  remoteId?: string;
};
export type TaskSelection = {
  connectionKey: string;
  threadId: string;
  ownerMessageId: string;
  parentTaskIds: readonly string[];
  toolCallId: string;
  taskId?: string;
};
export type SidePanelViewPreferences = {
  scrollTop: number;
  disclosure: ReadonlyMap<string, boolean>;
};
export const taskSelectionKey = (s: TaskSelection) =>
  s.taskId
    ? JSON.stringify([s.connectionKey, s.threadId, s.taskId])
    : JSON.stringify([
        s.connectionKey,
        s.threadId,
        s.ownerMessageId,
        s.parentTaskIds,
        s.toolCallId,
      ]);
type Panel = {
  owner: PanelOwner;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  selection: TaskSelection | null;
  selectTask: (s: TaskSelection) => void;
  clearSelection: () => void;
  getViewPreferences: (key: string) => SidePanelViewPreferences;
  setViewPreferences: (key: string, p: SidePanelViewPreferences) => void;
};
const Context = createContext<Panel | null>(null);
const DEFAULT_OWNER: PanelOwner = {
  connectionKey: "disconnected",
  threadId: "",
};
export function SidePanelProvider({
  children,
  owner = DEFAULT_OWNER,
  open: controlled,
  onOpenChange,
}: PropsWithChildren<{
  owner?: PanelOwner;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
}>) {
  const [visibility, setVisibility] = useState(
    readPersistedSidePanelVisibility,
  );
  const [selections, setSelections] = useState<Record<string, TaskSelection>>(
    {},
  );
  const views = useRef(new Map<string, SidePanelViewPreferences>());
  const ownerKey = JSON.stringify([owner.connectionKey, owner.threadId]);
  const remoteKey = owner.remoteId
    ? JSON.stringify([owner.connectionKey, owner.remoteId])
    : ownerKey;
  const open =
    controlled ?? visibility[ownerKey] ?? visibility[remoteKey] ?? false;
  const change = useCallback(
    (next: boolean) => {
      onOpenChange?.(next);
      setVisibility((prev) => {
        const value = { ...prev, [ownerKey]: next, [remoteKey]: next };
        writePersistedSidePanelVisibility(value);
        return value;
      });
    },
    [onOpenChange, ownerKey, remoteKey],
  );
  const selected = selections[ownerKey] ?? null;
  const selection = useMemo(
    () =>
      selected
        ? { ...selected, threadId: owner.remoteId ?? owner.threadId }
        : null,
    [selected, owner.remoteId, owner.threadId],
  );
  const selectTask = useCallback(
    (next: TaskSelection) => {
      if (
        next.connectionKey !== owner.connectionKey ||
        ![owner.threadId, owner.remoteId].includes(next.threadId)
      )
        return;
      setSelections((prev) => ({ ...prev, [ownerKey]: next }));
      change(true);
    },
    [owner.connectionKey, owner.threadId, owner.remoteId, ownerKey, change],
  );
  const clearSelection = useCallback(
    () =>
      setSelections((prev) => {
        const next = { ...prev };
        delete next[ownerKey];
        return next;
      }),
    [ownerKey],
  );
  const value = useMemo(
    () => ({
      owner,
      open,
      onOpenChange: change,
      selection,
      selectTask,
      clearSelection,
      getViewPreferences: (key: string) =>
        views.current.get(key) ?? {
          scrollTop: 0,
          disclosure: new Map<string, boolean>(),
        },
      setViewPreferences: (key: string, p: SidePanelViewPreferences) => {
        views.current.set(key, p);
      },
    }),
    [owner, open, change, selection, selectTask, clearSelection],
  );
  return <Context.Provider value={value}>{children}</Context.Provider>;
}
export function useSidePanel() {
  const value = useContext(Context);
  if (!value) throw new Error("SidePanelProvider required");
  return value;
}
