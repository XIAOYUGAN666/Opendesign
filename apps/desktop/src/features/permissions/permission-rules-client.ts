import { invoke } from "@tauri-apps/api/core";

export type PermissionRuleDecision =
  "allow" | "needsHumanApproval" | "forbidden";
export type PermissionRuleProtocol = "http" | "https" | "socks5";
export type PermissionRule =
  | { kind: "command"; prefix: string[]; decision: PermissionRuleDecision }
  | { kind: "read" | "write"; path: string; decision: PermissionRuleDecision }
  | {
      kind: "network";
      protocol: PermissionRuleProtocol;
      host: string;
      port: number;
      decision: PermissionRuleDecision;
    };

export type WorkspaceRulesBinding = {
  workspaceId: string;
  workspaceBindingVersion: number;
};
type RulesAction =
  | { action: "list" }
  | { action: "save"; expectedRevision: number; rule: PermissionRule }
  | { action: "remove"; expectedRevision: number; ruleId: string };

export type WorkspaceRules = {
  workspaceId: string;
  bindingVersion: number;
  revision: number;
  rules: { id: string; rule: PermissionRule }[];
};

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isRule(value: unknown): value is PermissionRule {
  if (
    !isObject(value) ||
    !["allow", "needsHumanApproval", "forbidden"].some(
      (decision) => decision === value.decision,
    )
  )
    return false;
  switch (value.kind) {
    case "command":
      return (
        Array.isArray(value.prefix) &&
        value.prefix.length > 0 &&
        value.prefix.every((argument) => typeof argument === "string")
      );
    case "read":
    case "write":
      return typeof value.path === "string" && value.path.length > 0;
    case "network":
      return (
        ["http", "https", "socks5"].some(
          (protocol) => protocol === value.protocol,
        ) &&
        typeof value.host === "string" &&
        Number.isInteger(value.port) &&
        typeof value.port === "number" &&
        value.port > 0 &&
        value.port <= 65535
      );
    default:
      return false;
  }
}

export async function workspacePermissionRules(
  binding: WorkspaceRulesBinding,
  action: RulesAction,
): Promise<WorkspaceRules> {
  const result = await invoke<unknown>("workspace_permission_rules", {
    workspaceId: binding.workspaceId,
    bindingVersion: binding.workspaceBindingVersion,
    action,
  });
  if (
    !isObject(result) ||
    result.workspaceId !== binding.workspaceId ||
    result.bindingVersion !== binding.workspaceBindingVersion ||
    !Number.isSafeInteger(result.revision) ||
    typeof result.revision !== "number" ||
    result.revision < 0 ||
    !Array.isArray(result.rules) ||
    !result.rules.every(
      (entry) =>
        isObject(entry) &&
        typeof entry.id === "string" &&
        /^[\da-f-]{36}$/u.test(entry.id) &&
        isRule(entry.rule),
    )
  )
    throw new Error("Invalid permission settings response");
  return {
    workspaceId: binding.workspaceId,
    bindingVersion: binding.workspaceBindingVersion,
    revision: result.revision,
    rules: result.rules,
  };
}
