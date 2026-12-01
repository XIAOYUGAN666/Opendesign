import Ajv2020 from "ajv/dist/2020";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import { getAgentServerFetch } from "@/lib/backend/transport/http-transport";
import schema from "./generated/agent-contract.schema.json";
import type { components } from "./generated/agent-contract";
export type EndTaskRequest = components["schemas"]["EndTaskRequestV1"];
export type EndTaskResult = components["schemas"]["EndTaskResultV1"];
export type EndTaskState = components["schemas"]["EndTaskStateV1"];
export type SteerRequest = components["schemas"]["SteerRequest"];
export type RootPauseStatus = components["schemas"]["RootPauseState"]["state"];
const ajv = new Ajv2020({ strict: true });
ajv.addFormat("password", true);
ajv.addFormat("uuid", /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/iu);
ajv.addFormat("date-time", (value: string) =>
  Number.isFinite(Date.parse(value)),
);
ajv.addKeyword("x-body-limit");
// Pydantic emits OpenAPI discriminator mappings alongside JSON Schema oneOf.
// The oneOf branches enforce the tagged union.
ajv.addKeyword("discriminator");
ajv.addSchema(schema, "agent");
const validators = new Map<string, ReturnType<typeof ajv.compile>>();
const failure = (category: string) => Object.freeze({ category });
function parse<T>(name: string, value: unknown): T {
  let validate = validators.get(name);
  if (!validate) {
    validate = ajv.compile({ $ref: `agent#/$defs/${name}` });
    validators.set(name, validate);
  }
  if (!validate(value)) throw failure("contractViolation");
  return value as T;
}
async function readJson(response: Response): Promise<unknown> {
  const declared = response.headers.get("content-length");
  if (
    declared &&
    (!/^\d+$/u.test(declared) || Number(declared) > 4 * 1024 * 1024)
  ) {
    void response.body?.cancel().catch(() => {});
    throw failure("contractViolation");
  }
  let bytes: ArrayBuffer;
  try {
    bytes = await response.arrayBuffer();
  } catch {
    throw failure("agentUnavailable");
  }
  if (bytes.byteLength > 4 * 1024 * 1024) throw failure("contractViolation");
  try {
    return JSON.parse(new TextDecoder().decode(bytes));
  } catch {
    throw failure("contractViolation");
  }
}
export function createPluginRequest(
  connection: AgentServerConnection,
  fetchImpl: typeof fetch = getAgentServerFetch(connection),
) {
  return async (path: string, init: RequestInit = {}) => {
    let response: Response;
    try {
      response = await fetchImpl(`${connection.agentServerUrl}${path}`, {
        ...init,
        cache: "no-store",
        redirect: "error",
        headers: {
          Authorization: `Bearer ${connection.uiAccessToken}`,
          ...(init.body ? { "Content-Type": "application/json" } : {}),
        },
      });
    } catch {
      throw failure("agentUnavailable");
    }
    if (response.status === 401 || response.status === 403) {
      void response.body?.cancel().catch(() => {});
      throw failure("forbidden");
    }
    if (!response.ok) {
      if (response.status === 409) {
        const body = await readJson(response);
        const category =
          body &&
          typeof body === "object" &&
          "error" in body &&
          body.error &&
          typeof body.error === "object" &&
          "category" in body.error
            ? body.error.category
            : undefined;
        if (
          typeof category === "string" &&
          [
            "preferenceConflict",
            "unknownTool",
            "identityConflict",
            "taskEndConflict",
            "resultUnknown",
            "configurationConflict",
            "pluginOperationInProgress",
            "marketplaceNotPublished",
            "steerStaleTurn",
            "steerUnavailable",
            "steerMessageConflict",
            "pauseUnavailable",
            "questionStale",
            "approvalSuperseded",
            "approvalStale",
          ].includes(category)
        )
          throw failure(category);
      }
      void response.body?.cancel().catch(() => {});
      throw failure("agentUnavailable");
    }
    return readJson(response);
  };
}

export function createSteerClient(connection: AgentServerConnection) {
  const request = createPluginRequest(connection);
  return async (threadId: string, value: SteerRequest, signal: AbortSignal) => {
    const result = parse<components["schemas"]["SteerReceipt"]>(
      "SteerReceipt",
      await request(
        `/threads/${encodeURIComponent(threadId)}/execution/steer`,
        {
          method: "POST",
          body: JSON.stringify(value),
          signal,
        },
      ),
    );
    if (
      result.threadId !== threadId ||
      result.logicalTurnId !== value.expectedLogicalTurnId ||
      result.messageId !== value.messageId
    )
      throw failure("contractViolation");
  };
}

export function createRootPauseClient(
  connection: AgentServerConnection,
  threadId: string,
  logicalTurnId: string,
) {
  const request = createPluginRequest(connection);
  const path = `/threads/${encodeURIComponent(threadId)}/execution/${encodeURIComponent(logicalTurnId)}/pause`;
  return async (
    signal: AbortSignal,
    value?: components["schemas"]["RootPauseRequest"],
  ) => {
    const result = parse<components["schemas"]["RootPauseState"]>(
      "RootPauseState",
      await request(
        path,
        value
          ? {
              method: "POST",
              body: JSON.stringify(value),
              signal,
            }
          : { signal },
      ),
    );
    if (result.threadId !== threadId || result.logicalTurnId !== logicalTurnId)
      throw failure("contractViolation");
    return result.state;
  };
}

export async function submitUserInputReply(
  connection: AgentServerConnection,
  threadId: string,
  value: components["schemas"]["UserInputSteerRequest"],
  signal: AbortSignal,
) {
  const request = createPluginRequest(connection);
  const reply = parse<components["schemas"]["UserInputSteerReceipt"]>(
    "UserInputSteerReceipt",
    await request(`/threads/${encodeURIComponent(threadId)}/execution/steer`, {
      method: "POST",
      body: JSON.stringify(value),
      signal,
    }),
  );
  if (
    reply.threadId !== threadId ||
    reply.logicalTurnId !== value.expectedLogicalTurnId ||
    reply.requestId !== value.requestId ||
    reply.messageId !== value.messageId
  ) {
    throw failure("contractViolation");
  }
}

export function parsePluginServers(value: unknown) {
  return parse<components["schemas"]["PluginServersView"]>(
    "PluginServersView",
    value,
  );
}

export const parsePluginSubagents = (value: unknown) =>
  parse<components["schemas"]["PluginSubagentsView"]>(
    "PluginSubagentsView",
    value,
  );

export const parsePluginSubagent = (value: unknown) =>
  parse<components["schemas"]["PluginSubagentDetail"]>(
    "PluginSubagentDetail",
    value,
  );

export function subagentApprovalInterrupts(
  detail: components["schemas"]["SubagentDetail"],
) {
  return detail.interrupts.map(({ id, payload }) => ({
    id,
    value: {
      actionRequests: payload.action_requests,
      reviewConfigs: payload.review_configs.map((config) => ({
        action_name: config.action_name,
        allowedDecisions: config.allowed_decisions,
      })),
    },
  }));
}

export function createSubagentClient(
  connection: AgentServerConnection,
  fetchImpl?: typeof fetch,
) {
  const request = createPluginRequest(connection, fetchImpl);
  const tasks = (threadId: string) =>
    `/threads/${encodeURIComponent(threadId)}/subagents`;
  const details = (threadId: string, taskId: string) =>
    `${tasks(threadId)}/${encodeURIComponent(taskId)}`;
  return {
    async roles(signal?: AbortSignal) {
      return parse<components["schemas"]["RoleOptions"]>(
        "RoleOptions",
        await request("/subagent-roles", { signal }),
      );
    },
    async list(threadId: string, signal?: AbortSignal) {
      return parse<components["schemas"]["SubagentList"]>(
        "SubagentList",
        await request(tasks(threadId), { signal }),
      );
    },
    async detail(threadId: string, taskId: string, signal?: AbortSignal) {
      return parse<components["schemas"]["SubagentDetail"]>(
        "SubagentDetail",
        await request(details(threadId, taskId), { signal }),
      );
    },
    async approve(
      threadId: string,
      taskId: string,
      body: components["schemas"]["ResumeSubagentApproval"],
    ) {
      return parse<components["schemas"]["SubagentView"]>(
        "SubagentView",
        await request(`${details(threadId, taskId)}/approval`, {
          method: "POST",
          body: JSON.stringify(body),
        }),
      );
    },
  };
}

export function parsePluginDiagnostic(value: unknown) {
  return parse<components["schemas"]["PluginDiagnostic"]>(
    "PluginDiagnostic",
    value,
  );
}

export function parsePluginSettingsActions(value: unknown) {
  return parse<components["schemas"]["SettingsActions"]>(
    "SettingsActions",
    value,
  );
}

export function parsePluginSettingsActionResult(value: unknown) {
  return parse<components["schemas"]["SettingsActionResult"]>(
    "SettingsActionResult",
    value,
  );
}

export function createPluginSessionClient(connection: AgentServerConnection) {
  const request = createPluginRequest(connection);
  return {
    async subscribeMcp(
      threadId: string,
      subscriptionId: string,
      active: boolean,
    ) {
      await request(
        `/plugin-runtime/threads/${encodeURIComponent(threadId)}/mcp/subscriptions/${encodeURIComponent(subscriptionId)}`,
        { method: active ? "PUT" : "DELETE" },
      );
    },
    async mcpStatus(threadId: string, signal?: AbortSignal) {
      const result = parse<components["schemas"]["ThreadMcpState"]>(
        "ThreadMcpState",
        await request(
          `/plugin-runtime/threads/${encodeURIComponent(threadId)}/mcp`,
          { signal },
        ),
      );
      return [...result.servers];
    },
  };
}

export function createPluginAgentClient(
  connection: AgentServerConnection,
  fetchImpl: typeof fetch = getAgentServerFetch(connection),
) {
  const request = createPluginRequest(connection, fetchImpl);
  return {
    async readEndTask(
      threadId: string,
      signal?: AbortSignal,
    ): Promise<EndTaskState> {
      parse("EndTaskStateV1", { threadId, result: null, continuation: null });
      const state = parse<EndTaskState>(
        "EndTaskStateV1",
        await request(
          `/threads/${threadId}/execution/end`,
          signal ? { signal } : {},
        ),
      );
      const { result, continuation } = state;
      if (
        state.threadId !== threadId ||
        (result !== null && result.threadId !== threadId) ||
        (result?.status === "ending"
          ? continuation === null ||
            continuation.threadId !== threadId ||
            continuation.requestId !== result.requestId
          : continuation !== null)
      )
        throw failure("contractViolation");
      return state;
    },
    async endTask(intent: EndTaskRequest): Promise<EndTaskResult> {
      parse("EndTaskRequestV1", intent);
      const result = parse<EndTaskResult>(
        "EndTaskResultV1",
        await request(
          `/threads/${encodeURIComponent(intent.threadId)}/execution/end`,
          { method: "POST", body: JSON.stringify(intent) },
        ),
      );
      if (
        result.threadId !== intent.threadId ||
        result.requestId !== intent.requestId
      )
        throw failure("contractViolation");
      return result;
    },
  };
}
