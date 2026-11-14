import { parseApiServerConnection } from "./api-server-contract";
import {
  assertKnowledgeId,
  parseDeletion,
  parseKnowledgeBaseDetail,
  parseKnowledgeBaseList,
  parseKnowledgeBaseSummary,
  parseKnowledgeDocumentDetail,
  parseKnowledgeDocumentList,
  parseKnowledgeIngestion,
  parseKnowledgeIngestionList,
  parseKnowledgeIngestionPolicy,
  parseKnowledgeVersionList,
  parseKnowledgeSchema,
  type KnowledgeBaseDetail,
  type KnowledgeBaseSummary,
  type KnowledgeDeletion,
  type KnowledgeDocumentDetail,
  type KnowledgeDocumentSummary,
  type KnowledgeDocumentVersion,
  type KnowledgeIngestion,
  type KnowledgeIngestionPolicy,
} from "./knowledge-contract";
import type {
  KnowledgeBaseOrderCommand,
  KnowledgeDocumentPatch,
  KnowledgeChunkQuery,
  KnowledgeChunkMutationCommand,
  KnowledgeDocumentBatchCommand,
} from "./knowledge-contract";

export type KnowledgeClientErrorCategory =
  | "apiUnavailable"
  | "requestTimeout"
  | "unauthorized"
  | "forbidden"
  | "notFound"
  | "conflict"
  | "validationRejected"
  | "contractViolation";

export class KnowledgeClientError extends Error {
  constructor(
    readonly category: KnowledgeClientErrorCategory,
    readonly retryable = category === "apiUnavailable" ||
      category === "requestTimeout",
  ) {
    super("Knowledge service request failed");
    this.name = "KnowledgeClientError";
  }
}

export type KnowledgeClientOptions = {
  readonly apiServerUrl: string;
  readonly publicAccessToken: string;
  readonly fetchImpl?: typeof fetch;
  readonly timeoutMs?: number;
};
export type KnowledgeRequestOptions = { readonly signal?: AbortSignal };
export type CreateKnowledgeBaseRequest = {
  readonly name: string;
  readonly description?: string | null;
};
export type PatchKnowledgeBaseRequest = {
  readonly name?: string;
  readonly description?: string | null;
  readonly sortOrder?: number;
};

const MAX_RESPONSE_BYTES = 1024 * 1024;

function categoryForStatus(status: number): KnowledgeClientErrorCategory {
  if (status === 401) return "unauthorized";
  if (status === 403) return "forbidden";
  if (status === 404) return "notFound";
  if (status === 409) return "conflict";
  if (status === 422) return "validationRejected";
  if ([408, 429, 500, 502, 503, 504].includes(status)) return "apiUnavailable";
  return "contractViolation";
}

function isAbortError(error: unknown) {
  return error instanceof DOMException && error.name === "AbortError";
}

function utf8ByteLength(value: string): number {
  let bytes = 0;
  for (const character of value) {
    const codePoint = character.codePointAt(0) ?? 0;
    bytes +=
      codePoint <= 0x7f
        ? 1
        : codePoint <= 0x7ff
          ? 2
          : codePoint <= 0xffff
            ? 3
            : 4;
    if (bytes > MAX_RESPONSE_BYTES) return bytes;
  }
  return bytes;
}

export class KnowledgeClient {
  private readonly apiServerUrl: string;
  private readonly publicAccessToken: string;
  private readonly fetchImpl: typeof fetch;
  private readonly timeoutMs: number;

  constructor(options: KnowledgeClientOptions) {
    const connection = parseApiServerConnection({
      apiServerUrl: options.apiServerUrl,
      publicAccessToken: options.publicAccessToken,
    });
    this.apiServerUrl = connection.apiServerUrl;
    this.publicAccessToken = connection.publicAccessToken;
    this.fetchImpl = options.fetchImpl ?? globalThis.fetch.bind(globalThis);
    this.timeoutMs = options.timeoutMs ?? 10_000;
  }

  private documentPath(base: string, document: string) {
    return `/api/v1/knowledge-bases/${assertKnowledgeId(base)}/documents/${assertKnowledgeId(document)}`;
  }

  getKnowledgeBaseOrder(options?: KnowledgeRequestOptions) {
    return this.request("/api/v1/knowledge-bases/order", {
      method: "GET",
      parse: (value) => parseKnowledgeSchema("KnowledgeBaseOrderView", value),
      signal: options?.signal,
    });
  }
  reorderKnowledgeBases(
    command: KnowledgeBaseOrderCommand,
    idempotencyKey = crypto.randomUUID(),
  ) {
    return this.request("/api/v1/knowledge-bases/order", {
      method: "PUT",
      body: command,
      headers: { "Idempotency-Key": assertKnowledgeId(idempotencyKey) },
      parse: (value) => parseKnowledgeSchema("KnowledgeBaseOrderView", value),
    });
  }
  patchKnowledgeDocument(
    base: string,
    document: string,
    command: KnowledgeDocumentPatch,
    idempotencyKey = crypto.randomUUID(),
  ) {
    return this.request(this.documentPath(base, document), {
      method: "PATCH",
      body: command,
      headers: { "Idempotency-Key": assertKnowledgeId(idempotencyKey) },
      parse: parseKnowledgeDocumentDetail,
    });
  }
  getKnowledgeDocumentInfo(
    base: string,
    document: string,
    options?: KnowledgeRequestOptions,
  ) {
    return this.request(this.documentPath(base, document) + "/info", {
      method: "GET",
      parse: (value) => parseKnowledgeSchema("KnowledgeDocumentInfo", value),
      signal: options?.signal,
    });
  }
  listKnowledgeChunks(
    base: string,
    document: string,
    query: KnowledgeChunkQuery,
    options?: KnowledgeRequestOptions,
  ) {
    const parameters = new URLSearchParams();
    for (const [key, value] of Object.entries(query)) {
      if (value === undefined || value === null || value === "") continue;
      for (const item of Array.isArray(value) ? value : [value])
        parameters.append(key, String(item));
    }
    return this.request(
      this.documentPath(base, document) + `/chunks?${parameters}`,
      {
        method: "GET",
        parse: (value) => parseKnowledgeSchema("KnowledgeChunkPage", value),
        signal: options?.signal,
      },
    );
  }
  mutateKnowledgeChunks(
    base: string,
    document: string,
    command: KnowledgeChunkMutationCommand,
    idempotencyKey = crypto.randomUUID(),
  ) {
    return this.request(
      this.documentPath(base, document) + "/chunk-mutations",
      {
        method: "POST",
        body: command,
        headers: { "Idempotency-Key": assertKnowledgeId(idempotencyKey) },
        parse: (value) => parseKnowledgeSchema("KnowledgeOperationView", value),
      },
    );
  }
  mutateKnowledgeDocuments(
    base: string,
    command: KnowledgeDocumentBatchCommand,
    idempotencyKey = crypto.randomUUID(),
  ) {
    return this.request(
      `/api/v1/knowledge-bases/${assertKnowledgeId(base)}/document-batch-operations`,
      {
        method: "POST",
        body: command,
        headers: { "Idempotency-Key": assertKnowledgeId(idempotencyKey) },
        parse: (value) => parseKnowledgeSchema("KnowledgeOperationView", value),
      },
    );
  }
  getKnowledgeOperation(id: string, options?: KnowledgeRequestOptions) {
    return this.request(
      `/api/v1/knowledge-operations/${assertKnowledgeId(id)}`,
      {
        method: "GET",
        parse: (value) => parseKnowledgeSchema("KnowledgeOperationView", value),
        signal: options?.signal,
      },
    );
  }
  getKnowledgePreview(
    base: string,
    document: string,
    version: string,
    options?: KnowledgeRequestOptions,
  ) {
    return this.request(
      this.documentPath(base, document) +
        `/previews/${assertKnowledgeId(version)}`,
      {
        method: "GET",
        parse: (value) => parseKnowledgeSchema("KnowledgePreviewView", value),
        signal: options?.signal,
      },
    );
  }
  getKnowledgeAssetRequest(
    base: string,
    document: string,
    version: string,
    asset: string,
  ) {
    return {
      url:
        this.apiServerUrl +
        this.documentPath(base, document) +
        `/versions/${assertKnowledgeId(version)}/assets/${assertKnowledgeId(asset)}`,
      headers: { Authorization: `Bearer ${this.publicAccessToken}` },
    };
  }
  async readKnowledgeAsset(
    base: string,
    document: string,
    version: string,
    asset: string,
    options?: KnowledgeRequestOptions,
  ) {
    const request = this.getKnowledgeAssetRequest(
      base,
      document,
      version,
      asset,
    );
    const response = await this.fetchImpl(request.url, {
      headers: request.headers,
      signal: options?.signal,
      redirect: "error",
    });
    if (!response.ok)
      throw new KnowledgeClientError(categoryForStatus(response.status));
    const media = (response.headers.get("content-type") ?? "").split(";")[0];
    if (
      !media ||
      !/^(application\/(json|pdf)|image\/(png|jpeg|webp|gif|bmp|jp2)|text\/html)$/u.test(
        media,
      ) ||
      !/^"[a-f0-9]{64}"$/u.test(response.headers.get("etag") ?? "")
    )
      throw new KnowledgeClientError("contractViolation", false);
    return response;
  }

  getIngestionPolicy(
    options?: KnowledgeRequestOptions,
  ): Promise<KnowledgeIngestionPolicy> {
    return this.request("/api/v1/knowledge-ingestion-policy", {
      method: "GET",
      parse: parseKnowledgeIngestionPolicy,
      signal: options?.signal,
    });
  }

  listKnowledgeBases(
    options: KnowledgeRequestOptions & {
      readonly includeDeleting?: boolean;
    } = {},
  ): Promise<readonly KnowledgeBaseSummary[]> {
    const query = options.includeDeleting ? "?includeDeleting=true" : "";
    return this.request(`/api/v1/knowledge-bases${query}`, {
      method: "GET",
      parse: parseKnowledgeBaseList,
      signal: options.signal,
    });
  }

  createKnowledgeBase(
    body: CreateKnowledgeBaseRequest,
    options?: KnowledgeRequestOptions,
  ): Promise<KnowledgeBaseSummary> {
    return this.request("/api/v1/knowledge-bases", {
      method: "POST",
      body,
      parse: parseKnowledgeBaseSummary,
      signal: options?.signal,
    });
  }

  getKnowledgeBase(
    knowledgeBaseId: string,
    options?: KnowledgeRequestOptions,
  ): Promise<KnowledgeBaseDetail> {
    return this.request(
      `/api/v1/knowledge-bases/${assertKnowledgeId(knowledgeBaseId)}`,
      {
        method: "GET",
        parse: parseKnowledgeBaseDetail,
        signal: options?.signal,
      },
    );
  }

  patchKnowledgeBase(
    knowledgeBaseId: string,
    body: PatchKnowledgeBaseRequest,
    options?: KnowledgeRequestOptions,
  ): Promise<KnowledgeBaseSummary> {
    return this.request(
      `/api/v1/knowledge-bases/${assertKnowledgeId(knowledgeBaseId)}`,
      {
        method: "PATCH",
        body,
        parse: parseKnowledgeBaseSummary,
        signal: options?.signal,
      },
    );
  }

  deleteKnowledgeBase(
    knowledgeBaseId: string,
    options?: KnowledgeRequestOptions,
  ): Promise<KnowledgeDeletion> {
    return this.request(
      `/api/v1/knowledge-bases/${assertKnowledgeId(knowledgeBaseId)}`,
      { method: "DELETE", parse: parseDeletion, signal: options?.signal },
    );
  }

  listKnowledgeDocuments(
    knowledgeBaseId: string,
    options?: KnowledgeRequestOptions,
  ): Promise<readonly KnowledgeDocumentSummary[]> {
    return this.request(
      `/api/v1/knowledge-bases/${assertKnowledgeId(knowledgeBaseId)}/documents`,
      {
        method: "GET",
        parse: parseKnowledgeDocumentList,
        signal: options?.signal,
      },
    );
  }

  listKnowledgeIngestions(
    knowledgeBaseId: string,
    options?: KnowledgeRequestOptions,
  ): Promise<readonly KnowledgeIngestion[]> {
    return this.request(
      `/api/v1/knowledge-bases/${assertKnowledgeId(knowledgeBaseId)}/ingestions`,
      {
        method: "GET",
        parse: parseKnowledgeIngestionList,
        signal: options?.signal,
      },
    );
  }

  getKnowledgeDocument(
    knowledgeBaseId: string,
    documentId: string,
    options?: KnowledgeRequestOptions,
  ): Promise<KnowledgeDocumentDetail> {
    return this.request(
      `/api/v1/knowledge-bases/${assertKnowledgeId(knowledgeBaseId)}/documents/${assertKnowledgeId(documentId)}`,
      {
        method: "GET",
        parse: parseKnowledgeDocumentDetail,
        signal: options?.signal,
      },
    );
  }

  listDocumentDeletions(baseId: string, options?: KnowledgeRequestOptions) {
    return this.request(
      `/api/v1/knowledge-bases/${assertKnowledgeId(baseId)}/document-deletions`,
      {
        method: "GET",
        signal: options?.signal,
        parse(value) {
          if (!Array.isArray(value))
            throw new Error("Invalid document deletions");
          return value.map((item) =>
            parseKnowledgeSchema("DocumentDeletionView", item),
          );
        },
      },
    );
  }

  deleteKnowledgeDocument(
    knowledgeBaseId: string,
    documentId: string,
    options?: KnowledgeRequestOptions,
  ): Promise<KnowledgeDeletion> {
    return this.request(
      `/api/v1/knowledge-bases/${assertKnowledgeId(knowledgeBaseId)}/documents/${assertKnowledgeId(documentId)}`,
      { method: "DELETE", parse: parseDeletion, signal: options?.signal },
    );
  }

  listKnowledgeVersions(
    knowledgeBaseId: string,
    documentId: string,
    options?: KnowledgeRequestOptions,
  ): Promise<readonly KnowledgeDocumentVersion[]> {
    return this.request(
      `/api/v1/knowledge-bases/${assertKnowledgeId(knowledgeBaseId)}/documents/${assertKnowledgeId(documentId)}/versions`,
      {
        method: "GET",
        parse: parseKnowledgeVersionList,
        signal: options?.signal,
      },
    );
  }

  acceptUrlIngestion(
    knowledgeBaseId: string,
    request: { readonly url: string; readonly idempotencyKey: string },
    options?: KnowledgeRequestOptions,
  ): Promise<KnowledgeIngestion> {
    return this.request(
      `/api/v1/knowledge-bases/${assertKnowledgeId(knowledgeBaseId)}/url-ingestions`,
      {
        method: "POST",
        body: { url: request.url },
        headers: {
          "Idempotency-Key": assertKnowledgeId(request.idempotencyKey),
        },
        parse: parseKnowledgeIngestion,
        signal: options?.signal,
      },
    );
  }

  getKnowledgeIngestion(
    jobId: string,
    options?: KnowledgeRequestOptions,
  ): Promise<KnowledgeIngestion> {
    return this.request(
      `/api/v1/knowledge-ingestions/${assertKnowledgeId(jobId)}`,
      {
        method: "GET",
        parse: parseKnowledgeIngestion,
        signal: options?.signal,
      },
    );
  }

  cancelKnowledgeIngestion(
    jobId: string,
    options?: KnowledgeRequestOptions,
  ): Promise<KnowledgeIngestion> {
    return this.ingestionCommand(jobId, "cancel", options);
  }

  retryKnowledgeIngestion(
    jobId: string,
    options?: KnowledgeRequestOptions,
  ): Promise<KnowledgeIngestion> {
    return this.ingestionCommand(jobId, "retry", options);
  }

  private ingestionCommand(
    jobId: string,
    action: "cancel" | "retry",
    options?: KnowledgeRequestOptions,
  ) {
    return this.request(
      `/api/v1/knowledge-ingestions/${assertKnowledgeId(jobId)}/${action}`,
      {
        method: "POST",
        body: {},
        headers: { "Idempotency-Key": crypto.randomUUID() },
        parse: parseKnowledgeIngestion,
        signal: options?.signal,
      },
    );
  }

  private async request<T>(
    path: string,
    options: {
      readonly method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
      readonly body?: unknown;
      readonly headers?: Readonly<Record<string, string>>;
      readonly parse: (value: unknown) => T;
      readonly signal?: AbortSignal;
    },
  ): Promise<T> {
    const controller = new AbortController();
    let timedOut = false;
    const abortFromCaller = () => controller.abort();
    options.signal?.addEventListener("abort", abortFromCaller, { once: true });
    if (options.signal?.aborted) controller.abort();
    const timeout = globalThis.setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, this.timeoutMs);
    try {
      const response = await this.fetchImpl(`${this.apiServerUrl}${path}`, {
        method: options.method,
        headers: {
          Accept: "application/json",
          Authorization: `Bearer ${this.publicAccessToken}`,
          ...(options.body === undefined
            ? {}
            : { "Content-Type": "application/json" }),
          ...options.headers,
        },
        ...(options.body === undefined
          ? {}
          : { body: JSON.stringify(options.body) }),
        signal: controller.signal,
      });
      if (!response.ok)
        throw new KnowledgeClientError(categoryForStatus(response.status));
      const declaredLength = response.headers.get("content-length");
      if (
        declaredLength !== null &&
        Number(declaredLength) > MAX_RESPONSE_BYTES
      ) {
        throw new KnowledgeClientError("contractViolation", false);
      }
      if (
        !(response.headers.get("content-type") ?? "")
          .toLowerCase()
          .includes("application/json")
      ) {
        throw new KnowledgeClientError("contractViolation", false);
      }
      const raw = await response.text();
      if (utf8ByteLength(raw) > MAX_RESPONSE_BYTES)
        throw new KnowledgeClientError("contractViolation", false);
      let payload: unknown;
      try {
        payload = JSON.parse(raw);
      } catch {
        throw new KnowledgeClientError("contractViolation", false);
      }
      try {
        return options.parse(payload);
      } catch {
        throw new KnowledgeClientError("contractViolation", false);
      }
    } catch (error) {
      if (error instanceof KnowledgeClientError) throw error;
      if (timedOut) throw new KnowledgeClientError("requestTimeout");
      if (isAbortError(error) && options.signal?.aborted) throw error;
      if (isAbortError(error)) throw new KnowledgeClientError("requestTimeout");
      throw new KnowledgeClientError("apiUnavailable");
    } finally {
      globalThis.clearTimeout(timeout);
      options.signal?.removeEventListener("abort", abortFromCaller);
    }
  }
}
