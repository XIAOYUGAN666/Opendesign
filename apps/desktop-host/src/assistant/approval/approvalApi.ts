import {
  isApprovalMode,
  isApprovalOutcome,
  isToolPolicy,
  isToolRisk,
  type ApprovalEvaluation,
  type ApprovalMode,
  type ApprovalThreadState,
  type HumanApprovalResolution,
  type TaskApprovalGrant,
  type ToolIdentity,
  type ToolPolicy,
} from "./types";

const SETTINGS_NAMESPACE = ["opendesign", "approval", "settings"] as const;
const SETTINGS_KEY = "defaults";
const TOOLS_NAMESPACE_PREFIX = ["opendesign", "approval", "tools"] as const;
const SCHEMA_VERSION = 1;

type StoreItem = {
  namespace: readonly string[];
  key: string;
  value: Record<string, unknown>;
};

export type ApprovalApiClient = {
  store: {
    getItem(
      namespace: readonly string[],
      key: string,
    ): Promise<StoreItem | null>;
    putItem(
      namespace: readonly string[],
      key: string,
      value: Record<string, unknown>,
      options?: { index?: false | string[] | null },
    ): Promise<void>;
    searchItems(
      namespace: readonly string[],
      options?: { limit?: number; offset?: number },
    ): Promise<{ items: readonly StoreItem[] }>;
    deleteItem(namespace: readonly string[], key: string): Promise<void>;
  };
  threads: {
    getState(threadId: string): Promise<unknown>;
    updateState(
      threadId: string,
      options: { values: Record<string, unknown> },
    ): Promise<unknown>;
  };
};

export type DefaultModeRead = {
  available: boolean;
  mode: ApprovalMode;
  persisted: boolean;
};

export type ToolPolicyRead = {
  available: boolean;
  policy?: ToolPolicy;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseEvaluation(value: unknown): ApprovalEvaluation | undefined {
  if (!isRecord(value)) return undefined;
  if (
    typeof value.tool_call_id !== "string" ||
    typeof value.connector_instance_id !== "string" ||
    typeof value.tool_name !== "string" ||
    typeof value.adapter_tool_name !== "string" ||
    !isApprovalMode(value.mode) ||
    !isApprovalOutcome(value.outcome) ||
    typeof value.source !== "string" ||
    !isToolRisk(value.risk) ||
    !Array.isArray(value.risk_codes) ||
    !value.risk_codes.every((code) => typeof code === "string") ||
    typeof value.reason !== "string" ||
    typeof value.reserved_action !== "boolean"
  ) {
    return undefined;
  }
  return {
    tool_call_id: value.tool_call_id,
    connector_instance_id: value.connector_instance_id,
    tool_name: value.tool_name,
    adapter_tool_name: value.adapter_tool_name,
    mode: value.mode,
    outcome: value.outcome,
    source: value.source,
    risk: value.risk,
    risk_codes: value.risk_codes,
    reason: value.reason,
    reserved_action: value.reserved_action,
  };
}

function parseResolution(value: unknown): HumanApprovalResolution | undefined {
  if (!isRecord(value)) return undefined;
  if (
    typeof value.tool_call_id !== "string" ||
    (value.decision !== "approve" && value.decision !== "reject")
  ) {
    return undefined;
  }
  return { tool_call_id: value.tool_call_id, decision: value.decision };
}

function parseTaskGrant(value: unknown): TaskApprovalGrant | undefined {
  if (!isRecord(value)) return undefined;
  if (
    typeof value.connector_instance_id !== "string" ||
    typeof value.tool_name !== "string" ||
    (value.granted_at !== undefined && typeof value.granted_at !== "string")
  ) {
    return undefined;
  }
  return {
    connector_instance_id: value.connector_instance_id,
    tool_name: value.tool_name,
    ...(typeof value.granted_at === "string" ? { granted_at: value.granted_at } : {}),
  };
}

function parseMany<T>(
  value: unknown,
  parse: (item: unknown) => T | undefined,
): readonly T[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item) => {
    const parsed = parse(item);
    return parsed === undefined ? [] : [parsed];
  });
}

function valuesFromThreadState(state: unknown): Record<string, unknown> {
  if (!isRecord(state) || !isRecord(state.values)) return {};
  return state.values;
}

export function createApprovalApi(client: ApprovalApiClient) {
  return {
    async getDefaultMode(): Promise<DefaultModeRead> {
      try {
        const item = await client.store.getItem(SETTINGS_NAMESPACE, SETTINGS_KEY);
        const mode = item?.value.default_mode;
        return {
          available: true,
          mode: isApprovalMode(mode) ? mode : "auto",
          persisted: isApprovalMode(mode),
        };
      } catch {
        return { available: false, mode: "auto", persisted: false };
      }
    },

    putDefaultMode(mode: ApprovalMode): Promise<void> {
      return client.store.putItem(
        SETTINGS_NAMESPACE,
        SETTINGS_KEY,
        { schema_version: SCHEMA_VERSION, default_mode: mode },
        { index: false },
      );
    },

    async getToolPolicy(identity: ToolIdentity): Promise<ToolPolicyRead> {
      try {
        const item = await client.store.getItem(
          [...TOOLS_NAMESPACE_PREFIX, identity.connectorInstanceId],
          identity.toolName,
        );
        const policy = item?.value.policy;
        return {
          available: true,
          ...(isToolPolicy(policy) ? { policy } : {}),
        };
      } catch {
        return { available: false };
      }
    },

    putToolPolicy(identity: ToolIdentity, policy: ToolPolicy): Promise<void> {
      return client.store.putItem(
        [...TOOLS_NAMESPACE_PREFIX, identity.connectorInstanceId],
        identity.toolName,
        { schema_version: SCHEMA_VERSION, policy },
        { index: false },
      );
    },

    async readApprovalThreadState(threadId: string): Promise<ApprovalThreadState> {
      const values = valuesFromThreadState(await client.threads.getState(threadId));
      return {
        ...(isApprovalMode(values.task_approval_mode)
          ? { taskMode: values.task_approval_mode }
          : {}),
        ...(isApprovalMode(values.active_run_approval_mode)
          ? { activeRunMode: values.active_run_approval_mode }
          : {}),
        autoDegraded: values.auto_degraded === true,
        evaluations: parseMany(values.approval_evaluations, parseEvaluation),
        resolutions: parseMany(
          values.human_approval_resolutions,
          parseResolution,
        ),
        taskGrants: parseMany(values.task_approval_grants, parseTaskGrant),
      };
    },

    putTaskMode(threadId: string, mode: ApprovalMode): Promise<unknown> {
      return client.threads.updateState(threadId, {
        values: { task_approval_mode: mode },
      });
    },

    async deleteConnectorPolicies(
      connectorInstanceId: string,
      pageSize = 100,
    ): Promise<void> {
      const namespace = [...TOOLS_NAMESPACE_PREFIX, connectorInstanceId];
      let offset = 0;
      while (true) {
        const page = await client.store.searchItems(namespace, {
          limit: pageSize,
          offset,
        });
        for (const item of page.items) {
          await client.store.deleteItem(item.namespace, item.key);
        }
        if (page.items.length < pageSize) return;
        offset += page.items.length;
      }
    },
  };
}
