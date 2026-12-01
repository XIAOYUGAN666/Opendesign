import { createWorkspaceRuntimeClient } from "@/features/workspaces/workspace-runtime-client";
import { TextDecoder, TextEncoder } from "util";

Object.assign(globalThis, { TextDecoder, TextEncoder });

const connection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent" as const,
  uiAccessToken: "agent-ui-access-token",
};
const workspaceId = "11111111-1111-4111-8111-111111111111";
const changesetId = "22222222-2222-4222-8222-222222222222";

function response(
  payload: object | Uint8Array,
  {
    status = 200,
    headers = {},
  }: {
    readonly status?: number;
    readonly headers?: Record<string, string>;
  } = {},
): Response {
  const bytes =
    payload instanceof Uint8Array
      ? payload
      : new TextEncoder().encode(JSON.stringify(payload));
  const normalizedHeaders = new Map(
    Object.entries(headers).map(([name, value]) => [name.toLowerCase(), value]),
  );
  return {
    status,
    ok: status >= 200 && status < 300,
    headers: {
      get: (name: string) => normalizedHeaders.get(name.toLowerCase()) ?? null,
    },
    arrayBuffer: async () => bytes.buffer.slice(0),
    blob: async () => ({ size: bytes.byteLength }),
  } as unknown as Response;
}

function readinessResponse() {
  return response(
    {
      schemaVersion: 1,
      workspaceId,
      workspaceBindingVersion: 1,
      ready: false,
      reason: "WORKSPACE_SYNC_CONFLICT",
      occupiedThreadId: "33333333-3333-4333-8333-333333333333",
      changeSetId: changesetId,
      expiresAt: "2026-09-11T00:00:00Z",
    },
    { headers: { "content-length": "301" } },
  );
}

describe("Workspace runtime client", () => {
  test("uses the fixed loopback readiness route and UI bearer token", async () => {
    const fetchImpl = jest.fn(async (url: string, init: RequestInit) => {
      expect(url).toBe(
        `http://127.0.0.1:8123/workspace-runtime/workspaces/${workspaceId}/readiness?bindingVersion=1`,
      );
      expect(init.redirect).toBe("error");
      expect(init.headers).toEqual({
        Authorization: "Bearer agent-ui-access-token",
      });
      return readinessResponse();
    }) as unknown as typeof fetch;
    const client = createWorkspaceRuntimeClient({ connection, fetchImpl });

    await expect(client.getReadiness(workspaceId, 1)).resolves.toMatchObject({
      reason: "WORKSPACE_SYNC_CONFLICT",
      changeSetId: changesetId,
    });
  });

  test("rejects a forged response association and redirects", async () => {
    const fetchImpl = jest.fn(async () =>
      response({
        schemaVersion: 1,
        workspaceId: changesetId,
        workspaceBindingVersion: 1,
        ready: true,
        reason: null,
        occupiedThreadId: null,
        changeSetId: null,
        expiresAt: null,
      }),
    ) as unknown as typeof fetch;
    const client = createWorkspaceRuntimeClient({ connection, fetchImpl });

    await expect(client.getReadiness(workspaceId, 1)).rejects.toEqual({
      category: "contractViolation",
    });

    const redirect = jest.fn(async () =>
      response({}, { status: 302 }),
    ) as unknown as typeof fetch;
    const redirectClient = createWorkspaceRuntimeClient({
      connection,
      fetchImpl: redirect,
    });
    await expect(redirectClient.getReadiness(workspaceId, 1)).rejects.toEqual({
      category: "unavailable",
    });
  });

  test("streams only a safe server filename for conflict export", async () => {
    const fetchImpl = jest.fn(async () =>
      response(new Uint8Array([1, 2, 3]), {
        headers: {
          "content-length": "3",
          "content-disposition": 'attachment; filename="workspace-changes.zip"',
        },
      }),
    ) as unknown as typeof fetch;
    const client = createWorkspaceRuntimeClient({ connection, fetchImpl });

    await expect(
      client.exportChangeSet(workspaceId, changesetId),
    ).resolves.toMatchObject({
      filename: "workspace-changes.zip",
    });
  });

  test("requests readiness for an exact selected Thread", async () => {
    const calls: Array<{ url: string; init: RequestInit }> = [];
    const fetchImpl = jest.fn(async (url: string, init: RequestInit) => {
      calls.push({ url, init });
      return response({
        schemaVersion: 1,
        workspaceId,
        workspaceBindingVersion: 1,
        ready: true,
        reason: null,
        occupiedThreadId: null,
        changeSetId: null,
        expiresAt: null,
      });
    }) as unknown as typeof fetch;
    const client = createWorkspaceRuntimeClient({ connection, fetchImpl });

    await client.getReadiness(
      workspaceId,
      1,
      "33333333-3333-4333-8333-333333333333",
    );

    expect(calls[0]?.url).toBe(
      `http://127.0.0.1:8123/workspace-runtime/workspaces/${workspaceId}/readiness?bindingVersion=1&threadId=33333333-3333-4333-8333-333333333333`,
    );
  });

  test("does not expose Workspace sandbox session mutation routes", async () => {
    const calls: Array<{ url: string; init: RequestInit }> = [];
    const fetchImpl = jest.fn(async (url: string, init: RequestInit) => {
      calls.push({ url, init });
      return response(new Uint8Array(), {
        status: 204,
        headers: { "content-length": "0" },
      });
    }) as unknown as typeof fetch;
    const client = createWorkspaceRuntimeClient({ connection, fetchImpl });

    expect("cleanupSession" in client).toBe(false);
    expect("recoverSession" in client).toBe(false);
    expect("abandonSession" in client).toBe(false);
    expect(calls).toEqual([]);
  });
});
