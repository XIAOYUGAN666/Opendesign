import { act, renderHook, waitFor } from "@testing-library/react";

import { useKnowledgeCatalog } from "@/features/knowledge/hooks/use-knowledge-catalog";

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

const base = {
  id: "11111111-1111-4111-8111-111111111111",
  name: "Engineering",
  description: null,
  sortOrder: 0,
  state: "active" as const,
  documentCount: 0,
  processingCount: 0,
  failedCount: 0,
  createdAt: "2026-09-12T01:02:03Z",
  updatedAt: "2026-09-12T01:02:03Z",
};

describe("useKnowledgeCatalog", () => {
  test("loads catalog and refreshes after deletion", async () => {
    const client = {
      listKnowledgeBases: jest.fn(async () => [base]),
      createKnowledgeBase: jest.fn(),
      patchKnowledgeBase: jest.fn(),
      deleteKnowledgeBase: jest.fn(async () => ({
        id: "22222222-2222-4222-8222-222222222222",
        knowledgeBaseId: base.id,
        documentId: null,
        state: "deleting" as const,
        errorCategory: null,
        createdAt: base.createdAt,
        updatedAt: base.updatedAt,
      })),
    };
    const { result } = renderHook(() => useKnowledgeCatalog({ client }));
    await waitFor(() => expect(result.current.phase).toBe("ready"));
    expect(result.current.bases).toEqual([base]);
    await act(async () => result.current.deleteBase(base.id));
    expect(client.deleteKnowledgeBase).toHaveBeenCalledWith(base.id);
    expect(client.listKnowledgeBases).toHaveBeenCalledTimes(2);
  });
});
