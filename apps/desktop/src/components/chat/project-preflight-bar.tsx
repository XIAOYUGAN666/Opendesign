"use client";

import { useState } from "react";

import { assertProjectId } from "@/lib/api-server/project-contract";
import type { ProjectSummary } from "@/lib/api-server/project-contract";
import type { ProjectDraftSelection } from "@/lib/projects/project-selection-store";
import type {
  ProjectSendGateReasonCode,
  ProjectSendGateResult,
} from "@/lib/projects/project-send-gate";
import { ProjectPicker } from "@/components/chat/project-picker";
import {
  ProjectRecoveryAction,
  type ProjectRecoveryKind,
} from "@/components/chat/project-recovery-action";

const RECENT_PROJECTS_STORAGE_KEY = "project-selection-recent.v1";
const MAX_RECENT_PROJECTS = 5;

function isProjectId(value: string): boolean {
  try {
    assertProjectId(value);
    return true;
  } catch {
    return false;
  }
}

function readRecentProjectIds(): string[] {
  if (typeof window === "undefined") return [];
  try {
    const value: unknown = JSON.parse(
      window.localStorage.getItem(RECENT_PROJECTS_STORAGE_KEY) ?? "[]",
    );
    if (!Array.isArray(value)) return [];
    return [
      ...new Set(
        value.filter(
          (projectId): projectId is string =>
            typeof projectId === "string" && isProjectId(projectId),
        ),
      ),
    ].slice(0, MAX_RECENT_PROJECTS);
  } catch {
    return [];
  }
}

function rememberProject(projectId: string): string[] {
  const next = [
    projectId,
    ...readRecentProjectIds().filter((id) => id !== projectId),
  ].slice(0, MAX_RECENT_PROJECTS);
  try {
    window.localStorage.setItem(
      RECENT_PROJECTS_STORAGE_KEY,
      JSON.stringify(next),
    );
  } catch {
    // Recent ordering is a convenience; selection remains in memory.
  }
  return next;
}

export type ProjectPreflightBarProps = {
  readonly projects: readonly ProjectSummary[];
  readonly selection: ProjectDraftSelection | null;
  readonly gate: ProjectSendGateResult;
  readonly onSelect: (project: ProjectSummary) => void;
  readonly onCreateProject: () => void;
  readonly onRetryApi?: (() => void) | undefined;
  readonly onRetryAgent?: (() => void) | undefined;
  readonly onRelink?: (() => void) | undefined;
  readonly onReloadProject?: (() => void) | undefined;
};

function recoveryKindForGate(
  reasonCode: ProjectSendGateReasonCode,
): ProjectRecoveryKind | null {
  switch (reasonCode) {
    case "API_UNAVAILABLE":
      return "api";
    case "AGENT_UNAVAILABLE":
      return "agent";
    case "PROJECT_UNAVAILABLE":
      return "project";
    case "WORKSPACE_BINDING_CHANGED":
      return "binding";
    case "MIGRATION_IN_PROGRESS":
      return "migration";
    case "RECOVERY_REQUIRED":
      return "recovery";
    case "E2B_UNAVAILABLE":
      return "e2b";
    default:
      return null;
  }
}

export function ProjectPreflightBar({
  projects,
  selection,
  gate,
  onSelect,
  onCreateProject,
  onRetryApi,
  onRetryAgent,
  onRelink,
  onReloadProject,
}: ProjectPreflightBarProps) {
  const [recentProjectIds, setRecentProjectIds] =
    useState(readRecentProjectIds);
  const selectedProject = projects.find(
    (project) => project.id === selection?.projectId,
  );
  const recoveryKind = gate.allowed
    ? null
    : recoveryKindForGate(gate.reasonCode);
  const availableRecentProjectIds = recentProjectIds.filter((projectId) =>
    projects.some((project) => project.id === projectId),
  );

  return (
    <div
      data-testid="project-preflight-bar"
      className="flex w-full min-w-(--composer-min-width) max-w-(--composer-max-width) flex-col gap-2 rounded-2xl border border-border/70 bg-card/70 p-3 text-sm"
    >
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-muted-foreground">项目</span>
        <ProjectPicker
          projects={projects}
          selectedProjectId={selection?.projectId}
          recentProjectIds={availableRecentProjectIds}
          onSelect={(project) => {
            setRecentProjectIds(rememberProject(project.id));
            onSelect(project);
          }}
          onCreateProject={onCreateProject}
        />
        {selectedProject ? (
          <span className="text-xs text-muted-foreground">
            {selectedProject.kind === "managed" ? "托管" : "本地关联"}
          </span>
        ) : null}
      </div>
      {!gate.allowed ? (
        recoveryKind ? (
          <ProjectRecoveryAction
            kind={recoveryKind}
            onRetryApi={onRetryApi}
            onRetryAgent={onRetryAgent}
            onRelink={onRelink}
            onReloadProject={onReloadProject}
          />
        ) : (
          <span role="status" className="text-xs text-muted-foreground">
            {gate.reason}
          </span>
        )
      ) : null}
    </div>
  );
}
