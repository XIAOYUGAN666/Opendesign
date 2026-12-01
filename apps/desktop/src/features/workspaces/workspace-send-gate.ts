import type { ApiServerLifecycleState } from "@/lib/backend/lifecycle/use-api-server-lifecycle";
import type { AgentServerLifecycleState } from "@/lib/backend/lifecycle/use-agent-server-lifecycle";
import type { WorkspaceDraftSelection } from "@/features/workspaces/workspace-selection-store";
import type { WorkspaceSummary } from "@/features/workspaces/workspace-contract";
import type { WorkspaceExecutionReadiness } from "@/features/workspaces/workspace-runtime-contract";
import type { ApplicationPermissionProfileState } from "@/features/permissions/hooks/use-application-permission-profile";

export type WorkspaceSendGateReasonCode =
  | "RECOVERY_REQUIRED"
  | "CATALOG_UNAVAILABLE"
  | "EXECUTION_UNAVAILABLE"
  | "WORKSPACE_REQUIRED"
  | "WORKSPACE_ARCHIVED"
  | "WORKSPACE_UNAVAILABLE"
  | "WORKSPACE_BINDING_CHANGED"
  | "WORKSPACE_BUSY"
  | "WORKSPACE_SYNC_CONFLICT"
  | "WORKSPACE_APPLY_RECOVERY_REQUIRED"
  | "PERMISSION_PROFILE_LOADING"
  | "PERMISSION_PROFILE_UNAVAILABLE"
  | "PERMISSION_PROFILE_UPDATING";

export type WorkspaceSendGateInput = {
  readonly recoveryRequired?: boolean;
  readonly apiState: ApiServerLifecycleState;
  readonly agentState: AgentServerLifecycleState;
  readonly selection: WorkspaceDraftSelection | null;
  readonly workspace: WorkspaceSummary | null;
  readonly execution: WorkspaceExecutionReadiness | null;
  readonly permissionProfile: ApplicationPermissionProfileState;
};

export type WorkspaceSendGateResult =
  | { readonly allowed: true; readonly disabled: false }
  | {
      readonly allowed: false;
      readonly disabled: true;
      readonly reasonCode: WorkspaceSendGateReasonCode;
      readonly reason: string;
    };

const REASONS: Readonly<Record<WorkspaceSendGateReasonCode, string>> = {
  RECOVERY_REQUIRED: "当前连接需要恢复后才能发送。",
  CATALOG_UNAVAILABLE: "暂时无法读取项目，请重试。",
  EXECUTION_UNAVAILABLE: "暂时无法检查项目是否可以执行，请重试。",
  WORKSPACE_REQUIRED: "发送前请选择一个项目。",
  WORKSPACE_ARCHIVED: "当前项目已归档，请重新选择项目。",
  WORKSPACE_UNAVAILABLE: "当前项目不可用，请重新关联项目。",
  WORKSPACE_BINDING_CHANGED: "项目绑定已变化，请重新选择项目。",
  WORKSPACE_BUSY: "项目正在使用。",
  WORKSPACE_SYNC_CONFLICT: "查看更改。",
  WORKSPACE_APPLY_RECOVERY_REQUIRED: "恢复项目。",
  PERMISSION_PROFILE_LOADING: "正在读取应用权限设置。",
  PERMISSION_PROFILE_UNAVAILABLE: "应用权限设置暂时不可用。",
  PERMISSION_PROFILE_UPDATING: "正在保存默认权限设置。",
};

function blocked(
  reasonCode: WorkspaceSendGateReasonCode,
): WorkspaceSendGateResult {
  return {
    allowed: false,
    disabled: true,
    reasonCode,
    reason: REASONS[reasonCode],
  };
}

export function evaluateWorkspaceSendGate(
  input: WorkspaceSendGateInput,
): WorkspaceSendGateResult {
  if (input.permissionProfile.phase === "loading") {
    return blocked("PERMISSION_PROFILE_LOADING");
  }
  if (input.permissionProfile.phase === "unavailable") {
    return blocked("PERMISSION_PROFILE_UNAVAILABLE");
  }
  if (input.permissionProfile.phase === "updating") {
    return blocked("PERMISSION_PROFILE_UPDATING");
  }

  if (input.recoveryRequired) {
    return blocked("RECOVERY_REQUIRED");
  }

  if (input.apiState.phase !== "ready") {
    return blocked("CATALOG_UNAVAILABLE");
  }
  if (input.agentState.phase !== "ready") {
    return blocked("EXECUTION_UNAVAILABLE");
  }

  if (!input.selection) {
    return blocked("WORKSPACE_REQUIRED");
  }
  if (!input.workspace) {
    return blocked("WORKSPACE_UNAVAILABLE");
  }
  if (input.workspace.status === "archived") {
    return blocked("WORKSPACE_ARCHIVED");
  }
  if (
    input.workspace.status !== "active" ||
    input.workspace.primaryWorkspace.status !== "active"
  ) {
    return blocked("WORKSPACE_UNAVAILABLE");
  }
  if (
    input.selection.workspaceId !== input.workspace.id ||
    input.selection.workspaceBindingVersion !==
      input.workspace.primaryWorkspace.bindingVersion
  ) {
    return blocked("WORKSPACE_BINDING_CHANGED");
  }

  if (input.execution && !input.execution.ready && input.execution.reason) {
    return blocked(input.execution.reason);
  }

  return { allowed: true, disabled: false };
}

export function workspaceSendGateReason(
  result: WorkspaceSendGateResult,
): string | undefined {
  return result.allowed ? undefined : result.reason;
}
