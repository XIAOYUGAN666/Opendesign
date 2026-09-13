import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import type { components } from "./generated/agent-contract";

export type PluginTools = components["schemas"]["PluginToolsV1"];
export type ToolPreferences = components["schemas"]["PreferenceResponseV1"];
export type ToolPreferenceUpdate =
  components["schemas"]["ToolPreferencesUpdateV1"];

const CONNECTOR = /^ci_[a-f0-9]{32}$/u;
const MAX_RESPONSE_BYTES = 4 * 1024 * 1024;

function invalid(): never {
  throw Object.freeze({ category: "contractViolation" });
}

async function readJson(response: Response): Promise<unknown> {
  const declared = response.headers.get("content-length");
  if (
    declared &&
    (!/^\d+$/u.test(declared) || Number(declared) > MAX_RESPONSE_BYTES)
  ) {
    return invalid();
  }
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (bytes.byteLength > MAX_RESPONSE_BYTES) return invalid();
  try {
    return JSON.parse(new TextDecoder().decode(bytes));
  } catch {
    return invalid();
  }
}

function parseTools(value: unknown): PluginTools {
  if (
    typeof value !== "object" ||
    value === null ||
    !Array.isArray((value as PluginTools).tools) ||
    (value as PluginTools).schemaVersion !== 1 ||
    typeof (value as PluginTools).connectorInstanceId !== "string" ||
    !(value as PluginTools).tools.every(
      (tool) =>
        typeof tool.name === "string" &&
        typeof tool.nativeToolName === "string" &&
        typeof tool.enabled === "boolean" &&
        ["ask", "always_allow", "block"].includes(tool.approval),
    )
  ) {
    return invalid();
  }
  return value as PluginTools;
}

export function createPluginAgentClient(
  connection: AgentServerConnection,
  fetchImpl: typeof fetch = fetch,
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
      throw Object.freeze({ category: "agentUnavailable" });
    }
    if (response.status === 401 || response.status === 403) {
      throw Object.freeze({ category: "forbidden" });
    }
    if (!response.ok) throw Object.freeze({ category: "agentUnavailable" });
    return readJson(response);
  };

  return {
    async getTools(connectorId: string): Promise<PluginTools> {
      if (!CONNECTOR.test(connectorId)) return invalid();
      return parseTools(
        await request(`/plugin-runtime/connectors/${connectorId}/tools`),
      );
    },
    async setPreferences(
      connectorId: string,
      update: ToolPreferenceUpdate,
    ): Promise<ToolPreferences> {
      if (!CONNECTOR.test(connectorId)) return invalid();
      const value = await request(
        `/plugin-runtime/connectors/${connectorId}/tool-preferences`,
        { method: "PUT", body: JSON.stringify(update) },
      );
      if (
        typeof value !== "object" ||
        value === null ||
        (value as ToolPreferences).schemaVersion !== 1 ||
        !Array.isArray((value as ToolPreferences).tools)
      ) {
        return invalid();
      }
      return value as ToolPreferences;
    },
  };
}
