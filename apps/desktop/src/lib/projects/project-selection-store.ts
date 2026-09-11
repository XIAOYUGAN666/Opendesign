import type { ProjectSummary } from "@/lib/api-server/project-contract";

export type ProjectDraftSelection = {
  readonly projectId: string;
  readonly workspaceBindingVersion: number;
};

export type ProjectSelectionPort = {
  getForInitialize(localThreadId: string): ProjectDraftSelection | null;
  bindRemote(
    localThreadId: string,
    remoteId: string,
    binding: ProjectDraftSelection,
  ): void;
  reset(localThreadId: string): void;
  subscribe(listener: () => void): () => void;
};

type Entry = {
  readonly draft: ProjectDraftSelection | null;
  readonly remoteId?: string;
  readonly binding?: ProjectDraftSelection;
};

function sameSelection(
  left: ProjectDraftSelection | undefined | null,
  right: ProjectDraftSelection | undefined | null,
) {
  return (
    left?.projectId === right?.projectId &&
    left?.workspaceBindingVersion === right?.workspaceBindingVersion
  );
}

function isValidSelection(value: ProjectDraftSelection): boolean {
  return (
    typeof value.projectId === "string" &&
    value.projectId.length > 0 &&
    Number.isSafeInteger(value.workspaceBindingVersion) &&
    value.workspaceBindingVersion > 0
  );
}

export function selectionFromProject(
  project: ProjectSummary,
): ProjectDraftSelection {
  return {
    projectId: project.id,
    workspaceBindingVersion: project.primaryWorkspace.bindingVersion,
  };
}

export function selectionFromRemoteCustom(
  custom: Record<string, unknown> | undefined,
): ProjectDraftSelection | null {
  if (!custom) return null;
  const projectId = custom.projectId;
  const workspaceBindingVersion = custom.workspaceBindingVersion;
  if (
    typeof projectId !== "string" ||
    typeof workspaceBindingVersion !== "number" ||
    !Number.isSafeInteger(workspaceBindingVersion) ||
    workspaceBindingVersion <= 0
  ) {
    return null;
  }
  return { projectId, workspaceBindingVersion };
}

export class ProjectSelectionStore implements ProjectSelectionPort {
  private readonly entries = new Map<string, Entry>();
  private readonly listeners = new Set<() => void>();

  getForInitialize(localThreadId: string): ProjectDraftSelection | null {
    const entry = this.entries.get(localThreadId);
    return entry?.binding ?? entry?.draft ?? null;
  }

  get(localThreadId: string): ProjectDraftSelection | null {
    return this.getForInitialize(localThreadId);
  }

  select(
    localThreadId: string,
    selection: ProjectDraftSelection | null,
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
    binding: ProjectDraftSelection,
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

  invalidateDrafts(selectableProjectIds: ReadonlySet<string>): void {
    let changed = false;
    for (const [localThreadId, entry] of this.entries) {
      if (
        !entry.binding &&
        entry.draft &&
        !selectableProjectIds.has(entry.draft.projectId)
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

export function createProjectSelectionStore() {
  return new ProjectSelectionStore();
}
