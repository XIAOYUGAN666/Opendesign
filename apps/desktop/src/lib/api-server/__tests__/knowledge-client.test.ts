import {
  KnowledgeClient,
  KnowledgeClientError,
} from "@/lib/api-server/knowledge-client";

const baseId = "11111111-1111-4111-8111-111111111111";
const jobId = "22222222-2222-4222-8222-222222222222";
const timestamp = "2026-09-12T01:02:03Z";
const base = {
  id: baseId,
  name: "Engineering",
  description: null,
  sortOrder: 0,
  state: "active",
  documentCount: 0,
  processingCount: 0,
  failedCount: 0,
  createdAt: timestamp,
  updatedAt: timestamp,
};
const ingestion = {
  id: jobId,
  knowledgeBaseId: baseId,
  documentId: null,
  sourceKind: "web_page",
  displayName: "Example",
  stage: "accepted",
  progress: 0,
  attempt: 1,
  segmentCount: null,
  confirmationRequired: false,
  errorCategory: null,
  createdAt: timestamp,
  updatedAt: timestamp,
};

function jsonResponse(payload: unknown, status = 200, length?: number) {
  const body = JSON.stringify(payload);
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: {
      get: (name: string) => {
        if (name === "content-type") return "application/json";
        if (name === "content-length")
          return length === undefined ? null : String(length);
        return null;
      },
    },
    text: async () => body,
  } as unknown as Response;
}

describe("KnowledgeClient", () => {
  test("uses fixed authenticated routes and exact request bodies", async () => {
    const fetchImpl = jest
      .fn()
      .mockResolvedValueOnce(jsonResponse([base]))
      .mockResolvedValueOnce(jsonResponse(ingestion, 201));
    const client = new KnowledgeClient({
      apiServerUrl: "http://127.0.0.1:8124",
      publicAccessToken: "d".repeat(64),
      fetchImpl: fetchImpl as typeof fetch,
    });

    await expect(client.listKnowledgeBases()).resolves.toEqual([base]);
    await expect(
      client.acceptUrlIngestion(baseId, {
        url: "https://example.com/guide",
        idempotencyKey: "33333333-3333-4333-8333-333333333333",
      }),
    ).resolves.toEqual(ingestion);

    expect(fetchImpl.mock.calls[0]?.[0]).toBe(
      "http://127.0.0.1:8124/api/v1/knowledge-bases",
    );
    expect(fetchImpl.mock.calls[1]?.[0]).toBe(
      `http://127.0.0.1:8124/api/v1/knowledge-bases/${baseId}/url-ingestions`,
    );
    expect(fetchImpl.mock.calls[1]?.[1]).toMatchObject({
      method: "POST",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${"d".repeat(64)}`,
        "Content-Type": "application/json",
        "Idempotency-Key": "33333333-3333-4333-8333-333333333333",
      },
      body: JSON.stringify({ url: "https://example.com/guide" }),
    });
  });

  test("maps safe errors and discards malformed successful bodies", async () => {
    const fetchImpl = jest
      .fn()
      .mockResolvedValueOnce(jsonResponse({ category: "anything" }, 404))
      .mockResolvedValueOnce(jsonResponse([{ ...base, path: "C:\\secret" }]));
    const client = new KnowledgeClient({
      apiServerUrl: "http://127.0.0.1:8124",
      publicAccessToken: "d".repeat(64),
      fetchImpl: fetchImpl as typeof fetch,
    });
    await expect(client.getKnowledgeBase(baseId)).rejects.toMatchObject({
      category: "notFound",
      retryable: false,
    });
    await expect(client.listKnowledgeBases()).rejects.toEqual(
      expect.objectContaining<Partial<KnowledgeClientError>>({
        category: "contractViolation",
        retryable: false,
      }),
    );
  });

  test("rejects declared oversized responses before parsing", async () => {
    const fetchImpl = jest
      .fn()
      .mockResolvedValue(jsonResponse([], 200, 1024 * 1024 + 1));
    const client = new KnowledgeClient({
      apiServerUrl: "http://127.0.0.1:8124",
      publicAccessToken: "d".repeat(64),
      fetchImpl: fetchImpl as typeof fetch,
    });
    await expect(client.listKnowledgeBases()).rejects.toMatchObject({
      category: "contractViolation",
    });
  });
});
