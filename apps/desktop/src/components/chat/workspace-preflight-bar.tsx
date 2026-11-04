"use client";

import { cn } from "@/lib/utils";
import type { WorkspaceSummary } from "@/lib/api-server/workspace-contract";
import type { WorkspaceDraftSelection } from "@/lib/workspaces/workspace-selection-store";
import type {
  WorkspaceSendGateReasonCode,
  WorkspaceSendGateResult,
} from "@/lib/workspaces/workspace-send-gate";
import { WorkspacePicker } from "@/components/chat/workspace-picker";
import {
  WorkspaceRecoveryAction,
  type WorkspaceRecoveryKind,
} from "@/components/chat/workspace-recovery-action";

export type WorkspacePreflightBarProps = {
  readonly workspaces: readonly WorkspaceSummary[];
  readonly selection: WorkspaceDraftSelection | null;
  readonly gate: WorkspaceSendGateResult;
  readonly onSelect: (workspace: WorkspaceSummary) => void;
  readonly onCreateWorkspace: () => void;
  readonly onRetryApi?: (() => void) | undefined;
  readonly onRetryAgent?: (() => void) | undefined;
  readonly onRelink?: (() => void) | undefined;
  readonly onReloadWorkspace?: (() => void) | undefined;
  readonly className?: string | undefined;
};

function recoveryKindForGate(
  reasonCode: WorkspaceSendGateReasonCode,
): WorkspaceRecoveryKind | null {
  switch (reasonCode) {
    case "API_UNAVAILABLE":
      return "api";
    case "AGENT_UNAVAILABLE":
      return "agent";
    case "WORKSPACE_UNAVAILABLE":
      return "workspace";
    case "WORKSPACE_BINDING_CHANGED":
      return "binding";
    case "RECOVERY_REQUIRED":
      return "recovery";
    default:
      return null;
  }
}

export function WorkspacePreflightBar({
  workspaces,
  selection,
  gate,
  onSelect,
  onCreateWorkspace,
  onRetryApi,
  onRetryAgent,
  onRelink,
  onReloadWorkspace,
  className,
}: WorkspacePreflightBarProps) {
  const recoveryKind = gate.allowed
    ? null
    : recoveryKindForGate(gate.reasonCode);
  return (
    <div
      data-testid="workspace-preflight-bar"
      className={cn(
        "relative z-0 -mt-2 mx-3 flex min-w-0 flex-col rounded-b-[var(--ds-radius-xxlarge)] bg-muted/40 px-3 pb-1.5 pt-3 text-sm",
        className,
      )}
    >
      <div className="flex flex-wrap items-center gap-2">
        <WorkspacePicker
          workspaces={workspaces}
          selectedWorkspaceId={selection?.workspaceId}
          onSelect={onSelect}
          onCreateWorkspace={onCreateWorkspace}
        />
        {!gate.allowed && recoveryKind ? (
          <WorkspaceRecoveryAction
            compact
            kind={recoveryKind}
            onRetryApi={onRetryApi}
            onRetryAgent={onRetryAgent}
            onRelink={onRelink}
            onReloadWorkspace={onReloadWorkspace}
          />
        ) : null}
      </div>
    </div>
  );
}
