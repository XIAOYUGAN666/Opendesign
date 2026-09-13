import { renderHook, waitFor } from "@testing-library/react";

import { useKnowledgeIngestions } from "@/hooks/use-knowledge-ingestions";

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

const terminal = {
  id: "22222222-2222-4222-8222-222222222222",
  knowledgeBaseId: "11111111-1111-4111-8111-111111111111",
  documentId: "33333333-3333-4333-8333-333333333333",
  sourceKind: "local_file" as const,
  displayName: "guide.pdf",
  stage: "published" as const,
  progress: 100,
  attempt: 1,
  segmentCount: null,
  confirmationRequired: false,
  errorCategory: null,
  createdAt: "2026-09-12T01:02:03Z",
  updatedAt: "2026-09-12T01:02:03Z",
};

describe("useKnowledgeIngestions", () => {
  test("does not poll terminal jobs and refreshes authoritative views once", async () => {
    const client = {
      listKnowledgeIngestions: jest.fn(),
      getKnowledgeIngestion: jest.fn(),
      confirmKnowledgeIngestion: jest.fn(),
      retryKnowledgeIngestion: jest.fn(),
    };
    const refreshCatalog = jest.fn(async () => undefined);
    const refreshDetail = jest.fn(async () => undefined);
    renderHook(() =>
      useKnowledgeIngestions({
        client,
        ingestions: [terminal],
        refreshCatalog,
        refreshDetail,
      }),
    );
    await waitFor(() => expect(refreshCatalog).toHaveBeenCalledTimes(1));
    expect(refreshDetail).toHaveBeenCalledTimes(1);
    expect(client.getKnowledgeIngestion).not.toHaveBeenCalled();
  });

  test("discovers recoverable jobs after a page reload", async () => {
    const recoverable = {
      ...terminal,
      stage: "retryable_failed" as const,
      progress: 25,
      errorCategory: "mineru_unavailable" as const,
    };
    const client = {
      listKnowledgeIngestions: jest.fn(async () => [recoverable]),
      getKnowledgeIngestion: jest.fn(),
      confirmKnowledgeIngestion: jest.fn(),
      retryKnowledgeIngestion: jest.fn(),
    };
    const { result } = renderHook(() =>
      useKnowledgeIngestions({
        client,
        knowledgeBaseId: recoverable.knowledgeBaseId,
        ingestions: [],
      }),
    );

    await waitFor(() => expect(result.current.jobs).toEqual([recoverable]));
    expect(client.listKnowledgeIngestions).toHaveBeenCalledWith(
      recoverable.knowledgeBaseId,
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );
  });
});
