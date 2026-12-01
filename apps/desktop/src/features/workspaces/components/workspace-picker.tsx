"use client";

import { useState } from "react";
import {
  Check,
  ChevronDown,
  Folder,
  FolderGit2,
  Plus,
  Search,
} from "lucide-react";
import { Combobox } from "@base-ui/react/combobox";

import type { WorkspaceSummary } from "@/features/workspaces/workspace-contract";
import { Button } from "@/components/ui/button";

function workspaceStatusLabel(workspace: WorkspaceSummary): string | undefined {
  if (workspace.status === "archived") return "已归档";
  if (workspace.status !== "active") return "暂不可用";
  if (workspace.primaryWorkspace.status !== "active") return "项目不可用";
  return undefined;
}

function isWorkspaceSelectable(workspace: WorkspaceSummary): boolean {
  // An unavailable workspace must remain selectable so the recovery action can
  // replace its missing workspace binding. It is still blocked by the send
  // gate until the relink succeeds.
  return workspace.status !== "archived";
}

export type WorkspacePickerProps = {
  readonly workspaces: readonly WorkspaceSummary[];
  readonly selectedWorkspaceId?: string;
  readonly disabled?: boolean;
  readonly onSelect: (workspace: WorkspaceSummary) => void;
  readonly onCreateWorkspace: () => void;
};

export function WorkspacePicker({
  workspaces,
  selectedWorkspaceId,
  disabled = false,
  onSelect,
  onCreateWorkspace,
}: WorkspacePickerProps) {
  const [open, setOpen] = useState(false);
  const selectedWorkspace = workspaces.find(
    (workspace) => workspace.id === selectedWorkspaceId,
  );

  return (
    <Combobox.Root<WorkspaceSummary>
      items={workspaces}
      open={open}
      onOpenChange={(nextOpen) => {
        setOpen(nextOpen);
      }}
      value={selectedWorkspace ?? null}
      onValueChange={(workspace) => {
        if (!workspace || workspace.status === "archived") return;
        onSelect(workspace);
        setOpen(false);
      }}
      itemToStringLabel={(workspace) => workspace.name}
      itemToStringValue={(workspace) => `${workspace.name} ${workspace.id}`}
      disabled={disabled}
    >
      <Combobox.Trigger
        render={
          <Button
            type="button"
            variant="outline"
            disabled={disabled}
            aria-label={selectedWorkspace?.name ?? "选择项目"}
            className="h-9 max-w-full justify-between gap-2 rounded-xl px-3"
          />
        }
      >
        <span className="flex min-w-0 items-center gap-2">
          <FolderGit2 aria-hidden="true" className="size-4 shrink-0" />
          <span className="truncate">
            {selectedWorkspace?.name ?? "选择项目"}
          </span>
        </span>
        <ChevronDown aria-hidden="true" className="size-4 shrink-0" />
      </Combobox.Trigger>
      <Combobox.Portal>
        <Combobox.Positioner
          align="start"
          sideOffset={4}
          className="isolate z-50"
        >
          <Combobox.Popup
            aria-label="项目选择"
            className="motion-reduce:animate-none! motion-reduce:transition-none! group/combobox-content w-[min(16.5rem,calc(100vw-1rem))] origin-(--transform-origin) overflow-hidden rounded-[var(--ds-radius-large)] bg-popover p-1.5 text-sm text-popover-foreground shadow-[var(--ds-shadow-overlay)] ring-1 ring-[var(--ds-border)] outline-hidden duration-100 data-[side=bottom]:slide-in-from-top-2 data-[side=inline-end]:slide-in-from-left-2 data-[side=inline-start]:slide-in-from-right-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2 data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95"
          >
            <div className="relative mb-1">
              <Combobox.Input
                aria-label="搜索项目"
                autoComplete="off"
                name="workspace-search"
                placeholder="搜索项目"
                className="h-8 w-full rounded-xl bg-transparent px-2 pl-7 text-sm outline-none placeholder:text-muted-foreground focus-visible:bg-muted/60"
              />
              <span className="pointer-events-none absolute inset-y-0 left-1.5 flex items-center">
                <Search aria-hidden="true" className="size-4 opacity-50" />
              </span>
            </div>
            <Combobox.Empty className="hidden px-2 py-6 text-center text-sm text-muted-foreground group-data-empty/combobox-content:block">
              没有匹配的项目
            </Combobox.Empty>
            <Combobox.List className="max-h-36 overflow-y-auto overscroll-contain outline-none [scrollbar-color:var(--color-border)_transparent] [scrollbar-width:thin] [&::-webkit-scrollbar]:w-2 [&::-webkit-scrollbar-thumb]:rounded-full [&::-webkit-scrollbar-thumb]:bg-border [&::-webkit-scrollbar-track]:bg-transparent">
              {(workspace: WorkspaceSummary) => {
                const statusLabel = workspaceStatusLabel(workspace);
                const selectable = isWorkspaceSelectable(workspace);
                return (
                  <Combobox.Item
                    key={workspace.id}
                    value={workspace}
                    disabled={!selectable}
                    className="relative flex h-7 w-full cursor-default items-center gap-2 rounded-lg py-1 pr-8 pl-2 text-body-small outline-none select-none data-highlighted:bg-muted data-selected:bg-muted data-disabled:pointer-events-none data-disabled:opacity-40"
                  >
                    <Folder aria-hidden="true" className="size-4 shrink-0" />
                    <span className="min-w-0 flex-1 truncate">
                      {workspace.name}
                      {statusLabel ? (
                        <span className="sr-only">，{statusLabel}</span>
                      ) : null}
                    </span>
                    <Combobox.ItemIndicator className="pointer-events-none absolute right-2 flex size-4 items-center justify-center">
                      <Check aria-hidden="true" className="size-4" />
                    </Combobox.ItemIndicator>
                  </Combobox.Item>
                );
              }}
            </Combobox.List>
            <div className="mt-1 border-t border-border/60 pt-1">
              <button
                type="button"
                className="flex h-7 w-full items-center gap-2 rounded-lg px-2 text-left text-body-small outline-none hover:bg-muted focus-visible:bg-muted"
                onClick={() => {
                  setOpen(false);
                  onCreateWorkspace();
                }}
              >
                <Plus aria-hidden="true" className="size-4" />
                <span>新建项目</span>
              </button>
            </div>
          </Combobox.Popup>
        </Combobox.Positioner>
      </Combobox.Portal>
    </Combobox.Root>
  );
}
