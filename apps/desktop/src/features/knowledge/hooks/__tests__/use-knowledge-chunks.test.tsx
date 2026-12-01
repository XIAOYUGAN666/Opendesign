import { act, renderHook, waitFor } from "@testing-library/react";
import { useKnowledgeChunks } from "@/features/knowledge/hooks/use-knowledge-chunks";
import { KnowledgeClientError } from "@/features/knowledge/knowledge-client";

jest.mock("@/lib/backend/lifecycle/api-server-provider", () => ({
  useApiServerRuntime: () => ({ state: { phase: "idle" } }),
}));
const base = "11111111-1111-4111-8111-111111111111";
const documentA = "22222222-2222-4222-8222-222222222222";
const documentB = "33333333-3333-4333-8333-333333333333";
const chunkA = "44444444-4444-4444-8444-444444444444";
const chunkB = "55555555-5555-4555-8555-555555555555";
const page = (documentId = documentA) => ({
  knowledgeBaseId: base,
  documentId,
  versionId: documentA,
  items: [],
  total: 0,
  filteredTotal: 0,
  page: 1,
  pageSize: 20 as const,
  facets: {},
});
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

test("isolates overlapping target operations", async () => {
  const first = deferred<{ operationId: string; state: "applied" }>();
  const second = deferred<{ operationId: string; state: "applied" }>();
  const client = {
    listKnowledgeChunks: jest.fn(async () => page()),
    mutateKnowledgeChunks: jest
      .fn()
      .mockImplementationOnce(() => first.promise)
      .mockImplementationOnce(() => second.promise),
    getKnowledgeOperation: jest.fn(),
  };
  const { result } = renderHook(() =>
    useKnowledgeChunks(base, documentA, {}, { client }),
  );
  await waitFor(() => expect(result.current.phase).toBe("ready"));
  let one!: Promise<unknown>;
  let two!: Promise<unknown>;
  act(() => {
    one = result.current.mutate({
      action: "disable",
      targets: [{ chunkId: chunkA, expectedRevision: 1 }],
    });
  });
  expect(result.current.pendingById.has(chunkA)).toBe(true);
  expect(result.current.pendingById.has(chunkB)).toBe(false);
  act(() => {
    two = result.current.mutate({
      action: "disable",
      targets: [{ chunkId: chunkB, expectedRevision: 1 }],
    });
  });
  await act(async () => {
    second.resolve({ operationId: chunkB, state: "applied" });
    await two;
  });
  expect(result.current.pendingById.has(chunkA)).toBe(true);
  expect(result.current.pendingById.has(chunkB)).toBe(false);
  await act(async () => {
    first.resolve({ operationId: chunkA, state: "applied" });
    await one;
  });
  expect(result.current.pendingById.size).toBe(0);
});

test("ignores previous document responses", async () => {
  const old = deferred<ReturnType<typeof page>>();
  const client = {
    listKnowledgeChunks: jest
      .fn()
      .mockImplementationOnce(() => old.promise)
      .mockResolvedValue(page(documentB)),
    mutateKnowledgeChunks: jest.fn(),
    getKnowledgeOperation: jest.fn(),
  };
  const { result, rerender } = renderHook(
    ({ document }) => useKnowledgeChunks(base, document, {}, { client }),
    { initialProps: { document: documentA } },
  );
  rerender({ document: documentB });
  await waitFor(() => expect(result.current.page?.documentId).toBe(documentB));
  await act(async () => old.resolve(page()));
  expect(result.current.page?.documentId).toBe(documentB);
});

test("reconciles unknown operation outcome", async () => {
  const client = {
    listKnowledgeChunks: jest.fn(async () => page()),
    mutateKnowledgeChunks: jest.fn(async () => ({
      operationId: chunkA,
      state: "queued" as const,
    })),
    getKnowledgeOperation: jest
      .fn()
      .mockRejectedValueOnce(new KnowledgeClientError("requestTimeout"))
      .mockResolvedValue({ operationId: chunkA, state: "applied" }),
  };
  const { result } = renderHook(() =>
    useKnowledgeChunks(base, documentA, {}, { client }),
  );
  await waitFor(() => expect(result.current.phase).toBe("ready"));
  await act(async () => {
    await result.current.mutate({
      action: "disable",
      targets: [{ chunkId: chunkA, expectedRevision: 1 }],
    });
  });
  expect(client.mutateKnowledgeChunks).toHaveBeenCalledTimes(1);
  expect(client.getKnowledgeOperation).toHaveBeenCalledTimes(2);
  expect(
    client.getKnowledgeOperation.mock.calls.every((call) => call[0] === chunkA),
  ).toBe(true);
});
