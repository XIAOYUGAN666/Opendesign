"use client";

import { cn } from "@/lib/utils";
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
  readonly onRecoverSession?: (() => void) | undefined;
  readonly onCleanupSession?: (() => void) | undefined;
  readonly onAbandonSession?: (() => void) | undefined;
  readonly className?: string | undefined;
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
    case "RECOVERY_REQUIRED":
      return "recovery";
    case "E2B_UNAVAILABLE":
      return "e2b";
    case "SANDBOX_RECOVERY_REQUIRED":
      return "sandboxRecover";
    case "SANDBOX_CLEANUP_REQUIRED":
      return "sandboxCleanup";
    case "SANDBOX_SESSION_LOST":
      return "sandboxLost";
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
  onRecoverSession,
  onCleanupSession,
  onAbandonSession,
  className,
}: ProjectPreflightBarProps) {
  const selectedProject = projects.find(
    (project) => project.id === selection?.projectId,
  );
  const recoveryKind = gate.allowed
    ? null
    : recoveryKindForGate(gate.reasonCode);
  return (
    <div
      data-testid="project-preflight-bar"
      className={cn(
        "relative z-0 -mt-2 mx-3 flex min-w-0 flex-col rounded-b-[20px] bg-muted/40 px-3 pb-1.5 pt-3 text-sm",
        className,
      )}
    >
      <div className="flex flex-wrap items-center gap-2">
        <ProjectPicker
          projects={projects}
          selectedProjectId={selection?.projectId}
          onSelect={onSelect}
          onCreateProject={onCreateProject}
        />
        {selectedProject ? (
          <span className="text-xs text-muted-foreground">
            {selectedProject.kind === "managed" ? "托管" : "本地关联"}
          </span>
        ) : null}
        {!gate.allowed && recoveryKind ? (
          <ProjectRecoveryAction
            compact
            kind={recoveryKind}
            onRetryApi={onRetryApi}
            onRetryAgent={onRetryAgent}
            onRelink={onRelink}
            onReloadProject={onReloadProject}
            onRecoverSession={onRecoverSession}
            onCleanupSession={onCleanupSession}
            onAbandonSession={onAbandonSession}
          />
        ) : null}
      </div>
    </div>
  );
}
