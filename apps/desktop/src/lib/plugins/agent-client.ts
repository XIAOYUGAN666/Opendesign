import Ajv2020 from "ajv/dist/2020";
import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import { getAgentServerFetch } from "@/lib/agent-server/http-transport";
import schema from "./generated/agent-contract.schema.json";
import type { components } from "./generated/agent-contract";
export type PluginTools = components["schemas"]["PluginToolsV2"];
export type ToolPreferences = components["schemas"]["PreferenceResponseV2"];
export type ToolPreferenceUpdate =
  components["schemas"]["ToolPreferencesUpdateV2"];
export type EndTaskRequest = components["schemas"]["EndTaskRequestV1"];
export type EndTaskResult = components["schemas"]["EndTaskResultV1"];
export type EndTaskState = components["schemas"]["EndTaskStateV1"];
const ajv = new Ajv2020({ strict: true });
ajv.addFormat("password", true);
ajv.addKeyword("x-body-limit");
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
function packageIdentity(id: string) {
  if (typeof id !== "string" || !/^[a-z0-9][a-z0-9_.-]{0,127}$/u.test(id))
    throw failure("contractViolation");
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
export function createPluginAgentClient(
  connection: AgentServerConnection,
  fetchImpl: typeof fetch = getAgentServerFetch(connection),
) {
  const request = async (path: string, init: RequestInit = {}) => {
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
          ].includes(category)
        )
          throw failure(category);
      }
      void response.body?.cancel().catch(() => {});
      throw failure("agentUnavailable");
    }
    return readJson(response);
  };
  const packageResult = <T extends { identity: { packageId: string } }>(
    name: string,
    packageId: string,
    value: unknown,
  ): T => {
    const result = parse<T>(name, value);
    if (result.identity.packageId !== packageId)
      throw failure("contractViolation");
    return result;
  };
  return {
    async tools(packageId: string): Promise<PluginTools> {
      packageIdentity(packageId);
      return packageResult(
        "PluginToolsV2",
        packageId,
        await request(`/plugin-runtime/packages/${packageId}/tools`),
      );
    },
    async preferences(packageId: string): Promise<ToolPreferences> {
      packageIdentity(packageId);
      return packageResult(
        "PreferenceResponseV2",
        packageId,
        await request(`/plugin-runtime/packages/${packageId}/tool-preferences`),
      );
    },
    async updatePreferences(
      packageId: string,
      update: ToolPreferenceUpdate,
    ): Promise<ToolPreferences> {
      packageIdentity(packageId);
      parse("ToolPreferencesUpdateV2", update);
      if (update.identity.packageId !== packageId)
        throw failure("contractViolation");
      const result = packageResult<ToolPreferences>(
        "PreferenceResponseV2",
        packageId,
        await request(
          `/plugin-runtime/packages/${packageId}/tool-preferences`,
          { method: "PUT", body: JSON.stringify(update) },
        ),
      );
      if (
        result.revision < update.expectedRevision ||
        result.identity.sourceIdentity !== update.identity.sourceIdentity
      )
        throw failure("contractViolation");
      return result;
    },
    async readEndTask(
      threadId: string,
      signal?: AbortSignal,
    ): Promise<EndTaskState> {
      parse("EndTaskStateV1", { threadId, result: null, continuation: null });
      const state = parse<EndTaskState>(
        "EndTaskStateV1",
        await request(
          `/plugin-runtime/threads/${threadId}/end`,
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
          `/plugin-runtime/threads/${encodeURIComponent(intent.threadId)}/end`,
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
