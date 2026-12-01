import { invoke as tauriInvoke, isTauri } from "@tauri-apps/api/core";

import {
  assertKnowledgeId,
  parseKnowledgeIngestionList,
  type KnowledgeIngestion,
  parseKnowledgeSchema,
} from "@/features/knowledge/knowledge-contract";
import type { components } from "@/features/knowledge/knowledge-contract.generated";

export async function saveKnowledgeDocument(
  knowledgeBaseId: string,
  documentId: string,
  versionId: string,
  options: PickKnowledgeFilesOptions = {},
): Promise<"saved" | "cancelled"> {
  if (!(options.isTauriRuntime ?? isTauri)())
    throw new KnowledgePickerError("browserDevelopmentUnavailable", false);
  const payload = await (options.invokeImpl ?? tauriInvoke)(
    "save_knowledge_document",
    {
      knowledgeBaseId: assertKnowledgeId(knowledgeBaseId),
      documentId: assertKnowledgeId(documentId),
      versionId: assertKnowledgeId(versionId),
    },
  );
  if (
    !isRecord(payload) ||
    Object.keys(payload).length !== 1 ||
    !["saved", "cancelled"].includes(String(payload.outcome))
  )
    throw new KnowledgePickerError("contractViolation", false);
  return payload.outcome as "saved" | "cancelled";
}

export async function pickKnowledgeChunkImage(
  knowledgeBaseId: string,
  documentId: string,
  idempotencyKey: string,
  options: PickKnowledgeFilesOptions = {},
): Promise<components["schemas"]["KnowledgeImageIntakeView"] | null> {
  if (!(options.isTauriRuntime ?? isTauri)())
    throw new KnowledgePickerError("browserDevelopmentUnavailable", false);
  const payload = await (options.invokeImpl ?? tauriInvoke)(
    "pick_knowledge_chunk_image",
    {
      knowledgeBaseId: assertKnowledgeId(knowledgeBaseId),
      documentId: assertKnowledgeId(documentId),
      idempotencyKey: assertKnowledgeId(idempotencyKey),
    },
  );
  if (!isRecord(payload))
    throw new KnowledgePickerError("contractViolation", false);
  if (payload.outcome === "cancelled" && Object.keys(payload).length === 1)
    return null;
  if (payload.outcome !== "accepted" || Object.keys(payload).length !== 2)
    throw new KnowledgePickerError("contractViolation", false);
  return parseKnowledgeSchema("KnowledgeImageIntakeView", payload.asset);
}

export type KnowledgeFileIntakeOutcome =
  | { readonly outcome: "cancelled" }
  | {
      readonly outcome: "accepted";
      readonly ingestions: readonly KnowledgeIngestion[];
    };

export type KnowledgePickerErrorCategory =
  "browserDevelopmentUnavailable" | "requestFailed" | "contractViolation";

export class KnowledgePickerError extends Error {
  constructor(
    readonly category: KnowledgePickerErrorCategory,
    readonly retryable = category === "requestFailed",
  ) {
    super("Knowledge file selection failed");
    this.name = "KnowledgePickerError";
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === "object" && !Array.isArray(value);
}

export function parseKnowledgeFileIntakeOutcome(
  value: unknown,
): KnowledgeFileIntakeOutcome {
  if (!isRecord(value))
    throw new Error("Invalid knowledge file intake outcome");
  if (value.outcome === "cancelled" && Object.keys(value).length === 1)
    return { outcome: "cancelled" };
  if (value.outcome === "accepted" && Object.keys(value).length === 2) {
    return {
      outcome: "accepted",
      ingestions: parseKnowledgeIngestionList(value.ingestions),
    };
  }
  throw new Error("Invalid knowledge file intake outcome");
}

export type PickKnowledgeFilesOptions = {
  readonly replaceDocumentId?: string;
  readonly isTauriRuntime?: () => boolean;
  readonly invokeImpl?: (
    command: string,
    args: Record<string, string>,
  ) => Promise<unknown>;
};

export async function pickKnowledgeFiles(
  knowledgeBaseId: string,
  idempotencyKey: string,
  options: PickKnowledgeFilesOptions = {},
): Promise<KnowledgeFileIntakeOutcome> {
  try {
    const baseId = assertKnowledgeId(knowledgeBaseId);
    const requestId = assertKnowledgeId(idempotencyKey);
    if (!(options.isTauriRuntime ?? isTauri)()) {
      throw new KnowledgePickerError("browserDevelopmentUnavailable", false);
    }
    const payload = await (options.invokeImpl ?? tauriInvoke)(
      "pick_knowledge_files",
      {
        knowledgeBaseId: baseId,
        idempotencyKey: requestId,
        ...(options.replaceDocumentId
          ? { replaceDocumentId: assertKnowledgeId(options.replaceDocumentId) }
          : {}),
      },
    );
    return parseKnowledgeFileIntakeOutcome(payload);
  } catch (error) {
    if (error instanceof KnowledgePickerError) throw error;
    if (
      error instanceof Error &&
      (error.message.startsWith("Invalid knowledge") ||
        error.message === "Invalid ingestion list")
    ) {
      throw new KnowledgePickerError("contractViolation", false);
    }
    throw new KnowledgePickerError("requestFailed");
  }
}
