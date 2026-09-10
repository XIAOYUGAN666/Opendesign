import {
  ProjectsClient,
  type ProjectsClientOptions,
} from "@/lib/api-server/projects-client";

const publicAccessToken = "b".repeat(64);
const projectId = "11111111-1111-4111-8111-111111111111";
const timestamp = "2026-09-10T00:00:00.000Z";

const project = {
  id: projectId,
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
  fetchImpl: NonNullable<ProjectsClientOptions["fetchImpl"]>,
) {
  return new ProjectsClient({
    apiServerUrl: "http://127.0.0.1:8124",
    publicAccessToken,
    fetchImpl,
    timeoutMs: 500,
  });
}

describe("ProjectsClient", () => {
  test("uses the public bearer token and narrow API routes", async () => {
    const fetchImpl = jest.fn(async () => jsonResponse([project]));
    const client = createClient(fetchImpl);

    await expect(
      client.listProjects({ includeArchived: true }),
    ).resolves.toEqual([project]);
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://127.0.0.1:8124/api/v1/projects?includeArchived=true",
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: `Bearer ${publicAccessToken}`,
        }),
        signal: expect.any(AbortSignal),
      }),
    );
  });

  test("maps project mutations to their explicit public routes", async () => {
    const fetchImpl = jest.fn(async () => jsonResponse(project));
    const client = createClient(fetchImpl);

    await client.createManagedProject({ name: "托管项目" });
    await client.createLinkedProject({
      folderIntentId: "33333333-3333-4333-8333-333333333333",
    });
    await client.renameProject(projectId, "新名称");
    await client.archiveProject(projectId);
    await client.relinkProject(
      projectId,
      "44444444-4444-4444-8444-444444444444",
    );

    const calls = (fetchImpl as jest.Mock).mock.calls as [
      string,
      RequestInit | undefined,
    ][];
    expect(calls.map(([url, init]) => [url, init?.method])).toEqual([
      ["http://127.0.0.1:8124/api/v1/projects", "POST"],
      ["http://127.0.0.1:8124/api/v1/projects", "POST"],
      [`http://127.0.0.1:8124/api/v1/projects/${projectId}`, "PATCH"],
      [`http://127.0.0.1:8124/api/v1/projects/${projectId}`, "PATCH"],
      [`http://127.0.0.1:8124/api/v1/projects/${projectId}/relink`, "POST"],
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
      ) as NonNullable<ProjectsClientOptions["fetchImpl"]>,
    );
    await expect(timeoutClient.listProjects()).rejects.toMatchObject({
      category: "requestTimeout",
    });

    const unavailableClient = createClient(
      jest.fn(async () => jsonResponse(null, 503)),
    );
    await expect(unavailableClient.listProjects()).rejects.toMatchObject({
      category: "apiUnavailable",
    });

    const contractClient = createClient(
      jest.fn(async () => jsonResponse({ canonicalRoot: "x" })),
    );
    await expect(contractClient.listProjects()).rejects.toMatchObject({
      category: "contractViolation",
    });
  });
});
