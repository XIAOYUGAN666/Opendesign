import { act, renderHook, waitFor } from "@testing-library/react";
import { KnowledgeClientError } from "@/features/knowledge/knowledge-client";

import { useKnowledgeDetail } from "@/features/knowledge/hooks/use-knowledge-detail";

jest.mock("@/lib/backend/lifecycle/api-server-provider", () => ({
  useApiServerRuntime: () => ({
    state: {
      phase: "ready",
      connection: {
        apiServerUrl: "http://127.0.0.1:8124",
        publicAccessToken: "d".repeat(64),
      },
    },
    retry: jest.fn(),
  }),
}));

describe("useKnowledgeDetail", () => {
  test("retains the same library on timeout and clears it when switching libraries", async () => {
    const first = "11111111-1111-4111-8111-111111111111";
    const second = "22222222-2222-4222-8222-222222222222";
    const snapshot = { id: first, documents: [] };
    const client = {
      getKnowledgeBase: jest
        .fn()
        .mockResolvedValueOnce(snapshot)
        .mockRejectedValue(new KnowledgeClientError("requestTimeout")),
      getKnowledgeDocument: jest.fn(),
      deleteKnowledgeDocument: jest.fn(),
    };
    const { result, rerender } = renderHook(
      ({ id }) => useKnowledgeDetail(id, { client }),
      { initialProps: { id: first } },
    );
    await waitFor(() => expect(result.current.base).toBe(snapshot));
    await act(() => result.current.reload());
    expect(result.current.error?.category).toBe("requestTimeout");
    expect(result.current.base).toBe(snapshot);
    rerender({ id: second });
    expect(result.current.base).toBeNull();
  });

  test("an old connection cannot lock or clear the same target in a new connection", async () => {
    let finishA!: (value: unknown) => void, finishB!: (value: unknown) => void;
    const make = () => ({
      getKnowledgeBase: jest.fn().mockResolvedValue({}),
      getKnowledgeDocument: jest.fn(),
      deleteKnowledgeDocument: jest.fn(),
      patchKnowledgeDocument: jest.fn(),
    });
    const first = make(),
      second = make();
    first.patchKnowledgeDocument.mockReturnValue(
      new Promise((resolve) => {
        finishA = resolve;
      }),
    );
    second.patchKnowledgeDocument.mockReturnValue(
      new Promise((resolve) => {
        finishB = resolve;
      }),
    );
    const target = "22222222-2222-4222-8222-222222222222",
      base = "11111111-1111-4111-8111-111111111111";
    const command = { expectedRevision: 1, enabled: false };
    const { result, rerender } = renderHook(
      ({ client }) => useKnowledgeDetail(base, { client }),
      { initialProps: { client: first } },
    );
    let a!: Promise<unknown>, b!: Promise<unknown>;
    act(() => {
      a = result.current.patchDocument(target, command);
    });
    rerender({ client: second });
    expect(result.current.pendingById.has(target)).toBe(false);
    act(() => {
      b = result.current.patchDocument(target, command);
    });
    await act(async () => {
      finishA({});
      await a;
    });
    expect(result.current.pendingById.has(target)).toBe(true);
    await act(async () => {
      finishB({});
      await b;
    });
    expect(result.current.pendingById.has(target)).toBe(false);
  });
  test.each(["patch", "batch"])(
    "reconciles unknown %s admission with its original idempotency key",
    async (mode) => {
      const admission = jest
        .fn()
        .mockRejectedValueOnce(new KnowledgeClientError("apiUnavailable", true))
        .mockResolvedValue({
          operationId: "11111111-1111-4111-8111-111111111111",
          state: "applied",
        });
      const client = {
        getKnowledgeBase: jest.fn().mockResolvedValue({}),
        getKnowledgeDocument: jest.fn(),
        deleteKnowledgeDocument: jest.fn(),
        patchKnowledgeDocument: admission,
        mutateKnowledgeDocuments: admission,
        getKnowledgeOperation: jest.fn(),
      };
      const { result } = renderHook(() =>
        useKnowledgeDetail("11111111-1111-4111-8111-111111111111", { client }),
      );
      await act(async () => {
        const promise =
          mode === "patch"
            ? result.current.patchDocument(
                "22222222-2222-4222-8222-222222222222",
                { expectedRevision: 1, enabled: false },
              )
            : result.current.batchDocuments({
                action: "disable",
                targets: [
                  {
                    documentId: "22222222-2222-4222-8222-222222222222",
                    expectedRevision: 1,
                  },
                ],
              });
        await expect(promise).resolves.toMatchObject({ state: "applied" });
      });
      expect(admission).toHaveBeenCalledTimes(2);
      const first = admission.mock.calls[0],
        second = admission.mock.calls[1];
      expect(first[first.length - 1]).toMatch(/^[0-9a-f-]{36}$/);
      expect(second).toEqual(first);
    },
  );
  test("aborts the stale base request when selection changes", async () => {
    const calls: Array<{ id: string; signal?: AbortSignal }> = [];
    const client = {
      getKnowledgeBase: jest.fn(
        (id: string, options?: { signal?: AbortSignal }) => {
          calls.push({ id, signal: options?.signal });
          return new Promise<never>(() => undefined);
        },
      ),
      getKnowledgeDocument: jest.fn(),
      deleteKnowledgeDocument: jest.fn(),
    };
    const first = "11111111-1111-4111-8111-111111111111";
    const second = "22222222-2222-4222-8222-222222222222";
    const { rerender } = renderHook(
      ({ id }) => useKnowledgeDetail(id, { client }),
      { initialProps: { id: first as string | null } },
    );
    await waitFor(() => expect(calls).toHaveLength(1));
    rerender({ id: second });
    await waitFor(() => expect(calls).toHaveLength(2));
    expect(calls[0]?.signal?.aborted).toBe(true);
  });
});
