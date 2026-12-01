import Ajv2020 from "ajv/dist/2020";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import { getAgentServerFetch } from "@/lib/backend/transport/http-transport";
import type { components } from "./knowledge-search.generated";
import schema from "./knowledge-search.schema.generated.json";

export type KnowledgeSearchRequest =
  components["schemas"]["KnowledgeSearchRequest"];
export type KnowledgeSearchResult =
  components["schemas"]["KnowledgeSearchResponse"];
export type KnowledgeSearchHit = components["schemas"]["LocatedChunk"];

const ajv = new Ajv2020({ strict: false });
ajv.addFormat("uuid", /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/iu);
ajv.addFormat("date", /^\d{4}-\d{2}-\d{2}$/u);
ajv.addSchema(schema, "knowledge-search");
const validate = ajv.compile({
  $ref: "knowledge-search#/components/schemas/KnowledgeSearchResponse",
});

export class KnowledgeSearchError extends Error {
  constructor(
    readonly category: "unavailable" | "translation_unconfigured" | "contract",
  ) {
    super("Knowledge search could not complete");
  }
}

export async function searchKnowledge(
  connection: AgentServerConnection,
  kind: "search" | "diagnostics",
  request: KnowledgeSearchRequest,
  signal: AbortSignal,
): Promise<KnowledgeSearchResult> {
  const response = await getAgentServerFetch(connection)(
    `${connection.agentServerUrl}/knowledge/${kind}`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${connection.uiAccessToken}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(request),
      signal: AbortSignal.any([signal, AbortSignal.timeout(45_000)]),
      redirect: "error",
      cache: "no-store",
    },
  );
  const raw = await response.text();
  if (raw.length > 1_048_576) throw new KnowledgeSearchError("contract");
  const result: unknown = JSON.parse(raw);
  if (!response.ok) {
    const missing =
      response.status === 503 &&
      (result as { error?: { category?: unknown } } | null)?.error?.category ===
        "knowledge_translation_unconfigured";
    throw new KnowledgeSearchError(
      missing ? "translation_unconfigured" : "unavailable",
    );
  }
  if (!validate(result)) throw new KnowledgeSearchError("contract");
  return result as KnowledgeSearchResult;
}
