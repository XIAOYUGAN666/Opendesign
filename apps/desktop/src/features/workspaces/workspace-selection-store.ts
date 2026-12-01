import type { WorkspaceSummary } from "@/features/workspaces/workspace-contract";

export type WorkspaceDraftSelection = {
  readonly workspaceId: string;
  readonly workspaceBindingVersion: number;
};

export type WorkspaceSelectionPort = {
  getForInitialize(localThreadId: string): WorkspaceDraftSelection | null;
  bindRemote(
    localThreadId: string,
    remoteId: string,
    binding: WorkspaceDraftSelection,
  ): void;
  reset(localThreadId: string): void;
  subscribe(listener: () => void): () => void;
};

type Entry = {
  readonly draft: WorkspaceDraftSelection | null;
  readonly remoteId?: string;
  readonly binding?: WorkspaceDraftSelection;
};

function sameSelection(
  left: WorkspaceDraftSelection | undefined | null,
  right: WorkspaceDraftSelection | undefined | null,
) {
  return (
    left?.workspaceId === right?.workspaceId &&
    left?.workspaceBindingVersion === right?.workspaceBindingVersion
  );
}

function isValidSelection(value: WorkspaceDraftSelection): boolean {
  return (
    typeof value.workspaceId === "string" &&
    value.workspaceId.length > 0 &&
    Number.isSafeInteger(value.workspaceBindingVersion) &&
    value.workspaceBindingVersion > 0
  );
}

export function selectionFromWorkspace(
  workspace: WorkspaceSummary,
): WorkspaceDraftSelection {
  return {
    workspaceId: workspace.id,
    workspaceBindingVersion: workspace.primaryWorkspace.bindingVersion,
  };
}

export function selectionFromRemoteCustom(
  custom: Record<string, unknown> | undefined,
): WorkspaceDraftSelection | null {
  if (!custom) return null;
  const workspaceId = custom.workspaceId;
  const workspaceBindingVersion = custom.workspaceBindingVersion;
  if (
    typeof workspaceId !== "string" ||
    typeof workspaceBindingVersion !== "number" ||
    !Number.isSafeInteger(workspaceBindingVersion) ||
    workspaceBindingVersion <= 0
  ) {
    return null;
  }
  return { workspaceId, workspaceBindingVersion };
}

export class WorkspaceSelectionStore implements WorkspaceSelectionPort {
  private readonly entries = new Map<string, Entry>();
  private readonly listeners = new Set<() => void>();

  getForInitialize(localThreadId: string): WorkspaceDraftSelection | null {
    const entry = this.entries.get(localThreadId);
    return entry?.binding ?? entry?.draft ?? null;
  }

  get(localThreadId: string): WorkspaceDraftSelection | null {
    return this.getForInitialize(localThreadId);
  }

  select(
    localThreadId: string,
    selection: WorkspaceDraftSelection | null,
  ): boolean {
    if (
      !localThreadId ||
      (selection !== null && !isValidSelection(selection))
    ) {
      return false;
    }
    const current = this.entries.get(localThreadId);
    if (current?.binding) return sameSelection(current.binding, selection);
    if (sameSelection(current?.draft, selection)) return true;
    if (selection === null) {
      this.entries.delete(localThreadId);
    } else {
      this.entries.set(localThreadId, { draft: selection });
    }
    this.emit();
    return true;
  }

  bindRemote(
    localThreadId: string,
    remoteId: string,
    binding: WorkspaceDraftSelection,
  ): void {
    if (!localThreadId || !remoteId || !isValidSelection(binding)) return;
    const current = this.entries.get(localThreadId);
    if (current?.binding && !sameSelection(current.binding, binding)) return;
    if (
      current?.remoteId === remoteId &&
      current.binding &&
      sameSelection(current.binding, binding)
    ) {
      return;
    }
    this.entries.set(localThreadId, { draft: null, remoteId, binding });
    this.emit();
  }

  reset(localThreadId: string): void {
    const current = this.entries.get(localThreadId);
    if (!current || current.binding) return;
    this.entries.delete(localThreadId);
    this.emit();
  }

  invalidateDrafts(selectableWorkspaceIds: ReadonlySet<string>): void {
    let changed = false;
    for (const [localThreadId, entry] of this.entries) {
      if (
        !entry.binding &&
        entry.draft &&
        !selectableWorkspaceIds.has(entry.draft.workspaceId)
      ) {
        this.entries.delete(localThreadId);
        changed = true;
      }
    }
    if (changed) this.emit();
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  private emit() {
    for (const listener of this.listeners) listener();
  }
}

export function createWorkspaceSelectionStore() {
  return new WorkspaceSelectionStore();
}
