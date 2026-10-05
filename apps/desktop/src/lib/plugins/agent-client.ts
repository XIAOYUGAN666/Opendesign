import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import type { PluginViewV1 } from "./generated/host-contract";
import type { components } from "./generated/agent-contract";

type AgentToolView = components["schemas"]["PluginToolView"];
export type PluginTools = Omit<
  components["schemas"]["PluginToolsV1"],
  "tools"
> & {
  readonly tools: readonly Pick<
    AgentToolView,
    | "name"
    | "nativeToolName"
    | "risk"
    | "enabled"
    | "approval"
    | "title"
    | "description"
  >[];
};
export type ToolPreferences = components["schemas"]["PreferenceResponseV1"];
export type ToolPreferenceUpdate =
  components["schemas"]["ToolPreferencesUpdateV1"];

const CONNECTOR = /^ci_[a-f0-9]{32}$/u;
const DIGEST = /^sha256:[a-f0-9]{64}$/u;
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

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isSafeRevision(value: unknown): value is number {
  return Number.isSafeInteger(value) && Number(value) >= 0;
}

function attachedConnector(plugin: PluginViewV1): string | undefined {
  const expectedKind =
    plugin.packageId === "rhino"
      ? "rhino"
      : plugin.packageId === "dlubal-rfem"
        ? "dlubalRfem"
        : undefined;
  if (!expectedKind || plugin.detail.kind !== expectedKind) return invalid();
  if (
    !["detached", "discovering", "attached", "error"].includes(
      plugin.detail.attachmentState,
    )
  ) {
    return invalid();
  }
  const connectorId = plugin.connectorInstanceId;
  if (
    connectorId !== null &&
    connectorId !== undefined &&
    !CONNECTOR.test(connectorId)
  ) {
    return invalid();
  }
  if (plugin.detail.attachmentState !== "attached") return undefined;
  if (
    !connectorId ||
    !CONNECTOR.test(connectorId) ||
    !isSafeRevision(plugin.generation)
  ) {
    return invalid();
  }
  return connectorId;
}

function parseTools(
  value: unknown,
  connectorId: string,
  generation: number,
): PluginTools {
  if (
    !isRecord(value) ||
    value.schemaVersion !== 1 ||
    value.connectorInstanceId !== connectorId ||
    value.generation !== generation ||
    !isSafeRevision(value.generation) ||
    !isSafeRevision(value.revision) ||
    typeof value.toolCatalogDigest !== "string" ||
    !DIGEST.test(value.toolCatalogDigest) ||
    !Array.isArray(value.tools)
  ) {
    return invalid();
  }
  const tools = value.tools.map((tool): PluginTools["tools"][number] => {
    if (
      !isRecord(tool) ||
      typeof tool.name !== "string" ||
      !tool.name ||
      typeof tool.nativeToolName !== "string" ||
      !tool.nativeToolName ||
      !["read_only", "write", "destructive", "unknown"].includes(
        String(tool.risk),
      ) ||
      typeof tool.enabled !== "boolean" ||
      !["ask", "always_allow", "block"].includes(String(tool.approval)) ||
      !(tool.title === null || typeof tool.title === "string") ||
      !(tool.description === null || typeof tool.description === "string")
    ) {
      return invalid();
    }
    return {
      name: tool.name,
      nativeToolName: tool.nativeToolName,
      risk: tool.risk as PluginTools["tools"][number]["risk"],
      enabled: tool.enabled,
      approval: tool.approval as "ask" | "always_allow" | "block",
      title: tool.title,
      description: tool.description,
    };
  });
  return {
    schemaVersion: 1,
    connectorInstanceId: connectorId,
    generation,
    revision: value.revision,
    toolCatalogDigest: value.toolCatalogDigest,
    tools,
  };
}

function parsePreferences(value: unknown): ToolPreferences {
  if (
    !isRecord(value) ||
    value.schemaVersion !== 1 ||
    typeof value.connectorInstanceId !== "string" ||
    !CONNECTOR.test(value.connectorInstanceId) ||
    !isSafeRevision(value.generation) ||
    !isSafeRevision(value.revision) ||
    !Array.isArray(value.tools) ||
    !value.tools.every(
      (tool) =>
        isRecord(tool) &&
        typeof tool.nativeToolName === "string" &&
        typeof tool.enabled === "boolean" &&
        ["ask", "always_allow", "block"].includes(String(tool.approval)),
    )
  ) {
    return invalid();
  }
  return value as ToolPreferences;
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
    if (!response.ok) {
      if (response.status === 409) {
        try {
          const body = await readJson(response);
          if (
            isRecord(body) &&
            isRecord(body.error) &&
            ["preferenceConflict", "unknownTool"].includes(
              String(body.error.category),
            )
          ) {
            throw Object.freeze({ category: body.error.category });
          }
        } catch (caught) {
          if (
            isRecord(caught) &&
            ["preferenceConflict", "unknownTool"].includes(
              String(caught.category),
            )
          ) {
            throw caught;
          }
        }
      }
      throw Object.freeze({ category: "agentUnavailable" });
    }
    return readJson(response);
  };

  return {
    async getTools(plugin: PluginViewV1): Promise<PluginTools | undefined> {
      const connectorId = attachedConnector(plugin);
      if (!connectorId) return undefined;
      const value = await request(
        `/plugin-runtime/connectors/${connectorId}/tools`,
      );
      return parseTools(value, connectorId, plugin.generation as number);
    },
    async setPreferences(
      connectorId: string,
      update: ToolPreferenceUpdate,
    ): Promise<ToolPreferences> {
      if (!CONNECTOR.test(connectorId)) return invalid();
      return parsePreferences(
        await request(
          `/plugin-runtime/connectors/${connectorId}/tool-preferences`,
          { method: "PUT", body: JSON.stringify(update) },
        ),
      );
    },
  };
}
