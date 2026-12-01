import {
  WorkspacesClient,
  type WorkspacesClientOptions,
} from "@/features/workspaces/workspaces-client";

const publicAccessToken = "b".repeat(64);
const workspaceId = "11111111-1111-4111-8111-111111111111";
const timestamp = "2026-09-10T00:00:00.000Z";

const workspace = {
  id: workspaceId,
  isListed: true,
  systemKey: null,
  name: "托管项目",
  kind: "managed" as const,
  status: "active" as const,
  sortOrder: 0,
  primaryWorkspace: {
    id: "22222222-2222-4222-8222-222222222222",
    kind: "managed" as const,
    displayName: "托管项目",
    displayPath: "…/托管项目",
    status: "active" as const,
    bindingVersion: 1,
    syncPolicyVersion: 1,
    lastValidatedAt: timestamp,
  },
  createdAt: timestamp,
  updatedAt: timestamp,
};

function jsonResponse(payload: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: () => null },
    json: async () => payload,
  } as unknown as Response;
}

function createClient(
  fetchImpl: NonNullable<WorkspacesClientOptions["fetchImpl"]>,
) {
  return new WorkspacesClient({
    apiServerUrl: "http://127.0.0.1:8124",
    publicAccessToken,
    fetchImpl,
    timeoutMs: 500,
  });
}

describe("WorkspacesClient", () => {
  test("uses the public bearer token and narrow API routes", async () => {
    const fetchImpl = jest.fn(async () => jsonResponse([workspace]));
    const client = createClient(fetchImpl);

    await expect(
      client.listWorkspaces({ includeArchived: true }),
    ).resolves.toEqual([workspace]);
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://127.0.0.1:8124/api/v1/workspaces?includeArchived=true",
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: `Bearer ${publicAccessToken}`,
        }),
        signal: expect.any(AbortSignal),
      }),
    );
  });

  test("maps workspace mutations to their explicit public routes", async () => {
    const fetchImpl = jest.fn(async () => jsonResponse(workspace));
    const client = createClient(fetchImpl);

    await client.createManagedWorkspace({ name: "托管项目" });
    await client.createLinkedWorkspace({
      folderIntentId: "33333333-3333-4333-8333-333333333333",
    });
    await client.renameWorkspace(workspaceId, "新名称");
    await client.archiveWorkspace(workspaceId);
    await client.relinkWorkspace(
      workspaceId,
      "44444444-4444-4444-8444-444444444444",
    );

    const calls = (fetchImpl as jest.Mock).mock.calls as [
      string,
      RequestInit | undefined,
    ][];
    expect(calls.map(([url, init]) => [url, init?.method])).toEqual([
      ["http://127.0.0.1:8124/api/v1/workspaces", "POST"],
      ["http://127.0.0.1:8124/api/v1/workspaces", "POST"],
      [`http://127.0.0.1:8124/api/v1/workspaces/${workspaceId}`, "PATCH"],
      [`http://127.0.0.1:8124/api/v1/workspaces/${workspaceId}`, "PATCH"],
      [`http://127.0.0.1:8124/api/v1/workspaces/${workspaceId}/relink`, "POST"],
    ]);
    expect(JSON.parse(calls[1][1]?.body as string)).toEqual({
      kind: "linked",
      workspaceIntentId: "33333333-3333-4333-8333-333333333333",
    });
  });

  test("returns safe categories for timeout, HTTP failure and bad payloads", async () => {
    const timeoutClient = createClient(
      jest.fn(
        (_input, init) =>
          new Promise<Response>((_resolve, reject) => {
            init?.signal?.addEventListener("abort", () =>
              reject(new DOMException("Timed out", "AbortError")),
            );
          }),
      ) as NonNullable<WorkspacesClientOptions["fetchImpl"]>,
    );
    await expect(timeoutClient.listWorkspaces()).rejects.toMatchObject({
      category: "requestTimeout",
    });

    const unavailableClient = createClient(
      jest.fn(async () => jsonResponse(null, 503)),
    );
    await expect(unavailableClient.listWorkspaces()).rejects.toMatchObject({
      category: "apiUnavailable",
    });

    const contractClient = createClient(
      jest.fn(async () => jsonResponse({ canonicalRoot: "x" })),
    );
    await expect(contractClient.listWorkspaces()).rejects.toMatchObject({
      category: "contractViolation",
    });
  });
});
