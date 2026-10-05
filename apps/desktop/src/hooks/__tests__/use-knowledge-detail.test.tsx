import { renderHook, waitFor } from "@testing-library/react";

import { useKnowledgeDetail } from "@/hooks/use-knowledge-detail";

jest.mock("@/components/api-server-provider", () => ({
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
