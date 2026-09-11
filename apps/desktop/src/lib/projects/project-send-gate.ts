import type { ApiServerLifecycleState } from "@/hooks/use-api-server-lifecycle";
import type { AgentServerLifecycleState } from "@/hooks/use-agent-server-lifecycle";
import type { ProjectDraftSelection } from "@/lib/projects/project-selection-store";
import type { ProjectSummary } from "@/lib/api-server/project-contract";
import type { ProjectExecutionReadiness } from "@/lib/agent-server/project-runtime-contract";
import type { ApplicationPermissionProfileState } from "@/hooks/use-application-permission-profile";

export type ProjectSendGateReasonCode =
  | "RECOVERY_REQUIRED"
  | "API_UNAVAILABLE"
  | "AGENT_UNAVAILABLE"
  | "PROJECT_REQUIRED"
  | "PROJECT_ARCHIVED"
  | "PROJECT_UNAVAILABLE"
  | "WORKSPACE_BINDING_CHANGED"
  | "E2B_CREDENTIAL_MISSING"
  | "E2B_UNAVAILABLE"
  | "PROJECT_WORKSPACE_BUSY"
  | "WORKSPACE_SYNC_CONFLICT"
  | "WORKSPACE_APPLY_RECOVERY_REQUIRED"
  | "SANDBOX_RECOVERY_REQUIRED"
  | "SANDBOX_CLEANUP_REQUIRED"
  | "SANDBOX_SESSION_LOST"
  | "PERMISSION_PROFILE_LOADING"
  | "PERMISSION_PROFILE_UNAVAILABLE"
  | "PERMISSION_PROFILE_TRANSITIONING"
  | "PERMISSION_PROFILE_RECOVERY_REQUIRED";

export type ProjectSendGateInput = {
  readonly recoveryRequired?: boolean;
  readonly apiState: ApiServerLifecycleState;
  readonly agentState: AgentServerLifecycleState;
  readonly selection: ProjectDraftSelection | null;
  readonly project: ProjectSummary | null;
  readonly execution: ProjectExecutionReadiness | null;
  readonly permissionProfile: ApplicationPermissionProfileState;
};

export type ProjectSendGateResult =
  | { readonly allowed: true; readonly disabled: false }
  | {
      readonly allowed: false;
      readonly disabled: true;
      readonly reasonCode: ProjectSendGateReasonCode;
      readonly reason: string;
    };

const REASONS: Readonly<Record<ProjectSendGateReasonCode, string>> = {
  RECOVERY_REQUIRED: "当前连接需要恢复后才能发送。",
  API_UNAVAILABLE: "项目服务暂时不可用，请先恢复连接。",
  AGENT_UNAVAILABLE: "Agent Server 暂时不可用，请先恢复连接。",
  PROJECT_REQUIRED: "发送前请选择一个项目。",
  PROJECT_ARCHIVED: "当前项目已归档，请重新选择项目。",
  PROJECT_UNAVAILABLE: "当前项目不可用，请重新关联工作区。",
  WORKSPACE_BINDING_CHANGED: "工作区绑定已变化，请重新选择项目。",
  E2B_CREDENTIAL_MISSING: "需要配置 E2B。",
  E2B_UNAVAILABLE: "执行环境不可用。",
  PROJECT_WORKSPACE_BUSY: "项目正在使用。",
  WORKSPACE_SYNC_CONFLICT: "查看更改。",
  WORKSPACE_APPLY_RECOVERY_REQUIRED: "恢复项目。",
  SANDBOX_RECOVERY_REQUIRED: "恢复远程工作。",
  SANDBOX_CLEANUP_REQUIRED: "清理远程环境。",
  SANDBOX_SESSION_LOST: "放弃失效任务。",
  PERMISSION_PROFILE_LOADING: "正在读取应用权限设置。",
  PERMISSION_PROFILE_UNAVAILABLE: "应用权限设置暂时不可用。",
  PERMISSION_PROFILE_TRANSITIONING: "应用权限正在切换，暂不能发送。",
  PERMISSION_PROFILE_RECOVERY_REQUIRED: "远程环境清理尚未确认，暂不能发送。",
};

function blocked(reasonCode: ProjectSendGateReasonCode): ProjectSendGateResult {
  return {
    allowed: false,
    disabled: true,
    reasonCode,
    reason: REASONS[reasonCode],
  };
}

export function evaluateProjectSendGate(
  input: ProjectSendGateInput,
): ProjectSendGateResult {
  if (input.permissionProfile.phase === "loading") {
    return blocked("PERMISSION_PROFILE_LOADING");
  }
  if (input.permissionProfile.phase === "unavailable") {
    return blocked("PERMISSION_PROFILE_UNAVAILABLE");
  }
  if (input.permissionProfile.phase === "updating") {
    return blocked("PERMISSION_PROFILE_TRANSITIONING");
  }
  if (input.permissionProfile.phase === "recovery-blocked") {
    return blocked("PERMISSION_PROFILE_RECOVERY_REQUIRED");
  }
  if (input.permissionProfile.snapshot.transition.state !== "ready") {
    return blocked(
      input.permissionProfile.snapshot.transition.state === "recovery_required"
        ? "PERMISSION_PROFILE_RECOVERY_REQUIRED"
        : "PERMISSION_PROFILE_TRANSITIONING",
    );
  }

  if (input.recoveryRequired) {
    return blocked("RECOVERY_REQUIRED");
  }

  if (input.apiState.phase !== "ready") {
    return blocked("API_UNAVAILABLE");
  }
  if (input.agentState.phase !== "ready") {
    return blocked("AGENT_UNAVAILABLE");
  }

  if (!input.selection) {
    return blocked("PROJECT_REQUIRED");
  }
  if (!input.project) {
    return blocked("PROJECT_UNAVAILABLE");
  }
  if (input.project.status === "archived") {
    return blocked("PROJECT_ARCHIVED");
  }
  if (
    input.project.status !== "active" ||
    input.project.primaryWorkspace.status !== "active"
  ) {
    return blocked("PROJECT_UNAVAILABLE");
  }
  if (
    input.selection.projectId !== input.project.id ||
    input.selection.workspaceBindingVersion !==
      input.project.primaryWorkspace.bindingVersion
  ) {
    return blocked("WORKSPACE_BINDING_CHANGED");
  }

  if (!input.execution) {
    return blocked("E2B_UNAVAILABLE");
  }
  if (!input.execution.ready) {
    return blocked(input.execution.reason ?? "E2B_UNAVAILABLE");
  }

  return { allowed: true, disabled: false };
}

export function projectSendGateReason(
  result: ProjectSendGateResult,
): string | undefined {
  return result.allowed ? undefined : result.reason;
}
