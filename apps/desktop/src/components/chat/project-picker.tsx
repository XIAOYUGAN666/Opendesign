"use client";

import { useMemo, useState } from "react";
import { Check, ChevronDown, FolderGit2, Plus } from "lucide-react";

import type { ProjectSummary } from "@/lib/api-server/project-contract";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Button } from "@/components/ui/button";

export function orderProjectsByRecent(
  projects: readonly ProjectSummary[],
  recentProjectIds: readonly string[],
): readonly ProjectSummary[] {
  const recency = new Map(
    recentProjectIds.map((projectId, index) => [projectId, index]),
  );
  return [...projects].sort((left, right) => {
    const leftRank = recency.get(left.id);
    const rightRank = recency.get(right.id);
    if (leftRank !== undefined || rightRank !== undefined) {
      if (leftRank === undefined) return 1;
      if (rightRank === undefined) return -1;
      return leftRank - rightRank;
    }
    return 0;
  });
}

function projectKindLabel(project: ProjectSummary): string {
  return project.kind === "managed" ? "托管项目" : "关联文件夹";
}

function projectStatusLabel(project: ProjectSummary): string | undefined {
  if (project.status === "archived") return "已归档";
  if (project.status !== "active") return "暂不可用";
  if (project.primaryWorkspace.status !== "active") return "工作区不可用";
  return undefined;
}

export type ProjectPickerProps = {
  readonly projects: readonly ProjectSummary[];
  readonly selectedProjectId?: string;
  readonly recentProjectIds?: readonly string[];
  readonly disabled?: boolean;
  readonly onSelect: (project: ProjectSummary) => void;
  readonly onCreateProject: () => void;
};

export function ProjectPicker({
  projects,
  selectedProjectId,
  recentProjectIds = [],
  disabled = false,
  onSelect,
  onCreateProject,
}: ProjectPickerProps) {
  const [open, setOpen] = useState(false);
  const orderedProjects = useMemo(
    () => orderProjectsByRecent(projects, recentProjectIds),
    [projects, recentProjectIds],
  );
  const selectedProject = projects.find(
    (project) => project.id === selectedProjectId,
  );

  return (
    <Popover
      open={open}
      onOpenChange={(nextOpen, eventDetails) => {
        if (!nextOpen && eventDetails.reason === "focus-out") return;
        setOpen(nextOpen);
      }}
    >
      <PopoverTrigger
        render={
          <Button
            type="button"
            variant="outline"
            disabled={disabled}
            aria-label={selectedProject?.name ?? "选择项目"}
            className="h-9 max-w-full justify-between gap-2 rounded-xl px-3"
          />
        }
      >
        <span className="flex min-w-0 items-center gap-2">
          <FolderGit2 aria-hidden="true" className="size-4 shrink-0" />
          <span className="truncate">
            {selectedProject?.name ?? "选择项目"}
          </span>
        </span>
        <ChevronDown aria-hidden="true" className="size-4 shrink-0" />
      </PopoverTrigger>
      <PopoverContent
        align="start"
        className="w-[min(22rem,calc(100vw-2rem))] p-1"
      >
        <Command>
          <CommandInput placeholder="搜索项目…" autoFocus />
          <CommandList>
            <CommandEmpty>没有匹配的项目</CommandEmpty>
            <CommandGroup heading="项目">
              {orderedProjects.map((project) => {
                const statusLabel = projectStatusLabel(project);
                const selectable =
                  project.status === "active" &&
                  project.primaryWorkspace.status === "active";
                return (
                  <CommandItem
                    key={project.id}
                    value={`${project.name} ${project.id}`}
                    disabled={!selectable}
                    onSelect={() => {
                      if (!selectable) return;
                      onSelect(project);
                      setOpen(false);
                    }}
                  >
                    <FolderGit2 aria-hidden="true" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate">{project.name}</span>
                      <span className="block text-xs text-muted-foreground">
                        {projectKindLabel(project)}
                        {statusLabel ? ` · ${statusLabel}` : ""}
                      </span>
                    </span>
                    {project.id === selectedProjectId ? (
                      <Check aria-hidden="true" className="size-4" />
                    ) : null}
                  </CommandItem>
                );
              })}
            </CommandGroup>
            <CommandGroup heading="操作">
              <CommandItem
                value="新建项目"
                onSelect={() => {
                  onCreateProject();
                  setOpen(false);
                }}
              >
                <Plus aria-hidden="true" />
                <span>新建项目</span>
              </CommandItem>
            </CommandGroup>
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}
