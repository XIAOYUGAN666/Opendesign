import { useEffect, useState } from "react";

const STORAGE_KEY = "sidebar.history.v1";
export type SidebarSection = "pinned" | "projects";

type SidebarHistoryPreferences = {
  readonly collapsed: readonly SidebarSection[];
  readonly pinnedWorkspaces: readonly string[];
  readonly pinnedThreads: readonly string[];
  readonly unreadThreads: readonly string[];
  readonly threadGroups: Readonly<Record<string, string | null>>;
};

const defaults: SidebarHistoryPreferences = {
  collapsed: [],
  pinnedWorkspaces: [],
  pinnedThreads: [],
  unreadThreads: [],
  threadGroups: {},
};

function isId(value: unknown): value is string {
  return typeof value === "string" && /^[a-z0-9_-]{1,128}$/iu.test(value);
}

function readIds(value: unknown): string[] {
  return Array.isArray(value) ? value.filter(isId) : [];
}

function readPreferences(): SidebarHistoryPreferences {
  try {
    const parsed: unknown = JSON.parse(
      window.localStorage.getItem(STORAGE_KEY) ?? "null",
    );
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed))
      return defaults;
    const value = parsed as Record<string, unknown>;
    const groups = value.threadGroups;
    return {
      collapsed: readIds(value.collapsed).filter(
        (section) => section === "pinned" || section === "projects",
      ),
      pinnedWorkspaces: readIds(value.pinnedWorkspaces),
      pinnedThreads: readIds(value.pinnedThreads),
      unreadThreads: readIds(value.unreadThreads),
      threadGroups: Object.fromEntries(
        groups && typeof groups === "object" && !Array.isArray(groups)
          ? Object.entries(groups).filter(
              ([id, group]) => isId(id) && (group === null || isId(group)),
            )
          : [],
      ),
    };
  } catch {
    return defaults;
  }
}

export function useWorkspaceSidebarPreferences() {
  const [preferences, setPreferences] = useState(readPreferences);

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(preferences));
    } catch {
      // Unavailable storage does not block sidebar actions.
    }
  }, [preferences]);

  function toggleList<
    K extends "pinnedWorkspaces" | "pinnedThreads" | "unreadThreads",
  >(key: K, id: string) {
    setPreferences((current) => ({
      ...current,
      [key]: current[key].includes(id)
        ? current[key].filter((item) => item !== id)
        : [...current[key], id],
    }));
  }

  return {
    preferences,
    toggleSection(section: SidebarSection) {
      setPreferences((current) => ({
        ...current,
        collapsed: current.collapsed.includes(section)
          ? current.collapsed.filter((item) => item !== section)
          : [...current.collapsed, section],
      }));
    },
    toggleWorkspacePin: (id: string) => toggleList("pinnedWorkspaces", id),
    toggleThreadPin: (id: string) => toggleList("pinnedThreads", id),
    toggleUnread: (id: string) => toggleList("unreadThreads", id),
    markRead(id: string) {
      setPreferences((current) =>
        current.unreadThreads.includes(id)
          ? {
              ...current,
              unreadThreads: current.unreadThreads.filter(
                (item) => item !== id,
              ),
            }
          : current,
      );
    },
    moveThread(id: string, workspaceId: string | null) {
      setPreferences((current) => ({
        ...current,
        threadGroups: { ...current.threadGroups, [id]: workspaceId },
      }));
    },
    forgetThread(id: string) {
      setPreferences((current) => {
        const threadGroups = { ...current.threadGroups };
        delete threadGroups[id];
        return {
          ...current,
          threadGroups,
          pinnedThreads: current.pinnedThreads.filter((item) => item !== id),
          unreadThreads: current.unreadThreads.filter((item) => item !== id),
        };
      });
    },
  };
}
