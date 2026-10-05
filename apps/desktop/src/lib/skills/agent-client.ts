import type { AgentServerConnection } from "@/lib/agent-server/agent-server-contract";
import type { components } from "./generated/agent-contract";

export type SkillAgentStatus = components["schemas"]["SkillActivationStatusV1"];
const ID = /^[a-z][a-z0-9-]{0,63}$/u;
const DIGEST = /^sha256:[a-f0-9]{64}$/u;

function invalid(): never {
  throw Object.freeze({ category: "contractViolation" });
}
function parse(value: unknown): SkillAgentStatus {
  if (typeof value !== "object" || value === null || Array.isArray(value))
    return invalid();
  const status = value as Record<string, unknown>;
  if (
    status.schemaVersion !== 1 ||
    !Number.isSafeInteger(status.revision) ||
    (status.hostGeneration !== null &&
      typeof status.hostGeneration !== "string") ||
    (status.hostRevision !== null &&
      !Number.isSafeInteger(status.hostRevision)) ||
    !Array.isArray(status.skills) ||
    status.skills.length > 256
  )
    return invalid();
  for (const item of status.skills) {
    if (
      typeof item !== "object" ||
      item === null ||
      !ID.test(String(item.id)) ||
      !DIGEST.test(String(item.digest)) ||
      typeof item.synced !== "boolean" ||
      typeof item.enabled !== "boolean"
    )
      return invalid();
  }
  return value as SkillAgentStatus;
}

export function createSkillAgentClient(
  connection: AgentServerConnection,
  fetchImpl: typeof fetch = fetch,
) {
  const base = connection.agentServerUrl;
  if (!/^http:\/\/127\.0\.0\.1:[1-9][0-9]{0,4}$/u.test(base)) return invalid();
  async function request(
    path: string,
    body?: object,
  ): Promise<SkillAgentStatus> {
    const response = await fetchImpl(`${base}${path}`, {
      method: body ? "PUT" : "GET",
      headers: {
        Authorization: `Bearer ${connection.uiAccessToken}`,
        ...(body ? { "Content-Type": "application/json" } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
      redirect: "error",
    });
    if (!response.ok) {
      if (response.status === 409)
        throw Object.freeze({ category: "revisionConflict" });
      throw Object.freeze({ category: "agentUnavailable" });
    }
    const declared = response.headers.get("content-length");
    if (declared && Number(declared) > 65536) return invalid();
    const bytes = await response.arrayBuffer();
    if (bytes.byteLength > 65536) return invalid();
    return parse(JSON.parse(new TextDecoder().decode(bytes)));
  }
  return {
    status: () => request("/skill-runtime/status"),
    activate: (id: string, expectedRevision: number, enabled: boolean) => {
      if (
        !ID.test(id) ||
        !Number.isSafeInteger(expectedRevision) ||
        expectedRevision < 0
      )
        return invalid();
      return request(`/skill-runtime/skills/${id}/activation`, {
        expectedRevision,
        enabled,
      });
    },
  };
}

export function projectSkillStatus<
  T extends {
    id: string;
    digest: string;
    installState: string;
    revision: number;
  },
>(entries: readonly T[], status?: SkillAgentStatus) {
  return entries.map((entry) => {
    const item = status?.skills.find(
      (value) => value.id === entry.id && value.digest === entry.digest,
    );
    const synced =
      entry.installState === "installed" &&
      Boolean(
        item?.synced &&
        status?.hostGeneration &&
        status.hostRevision != null &&
        status.hostRevision >= entry.revision,
      );
    return { ...entry, synced, enabled: synced && Boolean(item?.enabled) };
  });
}
