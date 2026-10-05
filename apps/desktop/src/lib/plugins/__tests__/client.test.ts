import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import { createPluginHostClient } from "@/lib/plugins/client";
import { createPluginHostClient as createE2EPluginHostClient } from "@/lib/plugins/e2e-client";
import type { PluginViewV1 } from "@/lib/plugins/generated/host-contract";
import type { PluginOperationV2 } from "@/lib/plugins/generated/host-contract";

function unsafeKeys(value: unknown): string[] {
  if (Array.isArray(value)) return value.flatMap(unsafeKeys);
  if (typeof value !== "object" || value === null) return [];
  return Object.entries(value).flatMap(([key, child]) => [
    key,
    ...unsafeKeys(child),
  ]);
}

describe("plugin Host client", () => {
  it("shows both immutable public states in an ordinary browser and closes mutations", async () => {
    const client = createPluginHostClient({ isTauriRuntime: () => false });

    await expect(client.list()).resolves.toEqual(browserPluginCatalog);
    expect(browserPluginCatalog.map((plugin) => plugin.packageId)).toEqual([
      "dlubal-rfem",
      "rhino",
    ]);
    expect(browserPluginCatalog.map((plugin) => plugin.detail.kind)).toEqual([
      "dlubalRfem",
      "rhino",
    ]);
    await expect(
      client.retry({
        requestId: crypto.randomUUID(),
        packageId: "rhino",
        expectedRevision: 1,
      }),
    ).rejects.toEqual({ category: "nativeUnavailable" });
  });

  it("runtime-validates both details and rejects cross-plugin fields and pairings", async () => {
    const invokeImpl = jest.fn(
      async (): Promise<unknown> => browserPluginCatalog,
    );
    const client = createPluginHostClient({
      isTauriRuntime: () => true,
      invokeImpl: invokeImpl as never,
    });

    await expect(client.list()).resolves.toEqual(browserPluginCatalog);

    const rhino = browserPluginCatalog.find(
      (item) => item.packageId === "rhino",
    )!;
    const rfem = browserPluginCatalog.find(
      (item) => item.packageId === "dlubal-rfem",
    )!;
    const rhinoWithRfemField = {
      ...rhino,
      detail: { ...rhino.detail, credentialConfigured: false },
    };
    invokeImpl.mockResolvedValueOnce([rhinoWithRfemField]);
    await expect(client.list()).rejects.toEqual({
      category: "contractViolation",
    });

    invokeImpl.mockResolvedValueOnce([
      { ...rfem, packageId: "rhino" },
    ] satisfies readonly PluginViewV1[] as never);
    await expect(client.list()).rejects.toEqual({
      category: "contractViolation",
    });

    invokeImpl.mockResolvedValueOnce([
      {
        ...rhino,
        presentation: { ...rhino.presentation, iconKey: "dlubalRfem" },
      },
    ]);
    await expect(client.list()).rejects.toEqual({
      category: "contractViolation",
    });

    invokeImpl.mockResolvedValueOnce([
      {
        ...rhino,
        presentation: {
          ...rhino.presentation,
          links: [{ label: "unsafe", url: "javascript:alert(1)" }],
        },
      },
    ]);
    await expect(client.list()).rejects.toEqual({
      category: "contractViolation",
    });
  });

  it("sends tagged install requests and narrow refresh/retry commands", async () => {
    const operation: PluginOperationV2 = {
      schemaVersion: 2,
      operationId: "request-id",
      packageId: "rhino",
      kind: "install",
      state: "queued",
      stage: "queued",
      revision: 1,
      bytesCompleted: null,
      bytesTotal: null,
      cancelRequested: false,
      canCancel: true,
      startedAtMs: 1,
      updatedAtMs: 1,
      error: null,
    };
    const invokeImpl = jest.fn(async (): Promise<unknown> => operation);
    const client = createPluginHostClient({
      isTauriRuntime: () => true,
      invokeImpl: invokeImpl as never,
    });
    const rhino = browserPluginCatalog.find(
      (item) => item.packageId === "rhino",
    )!;
    const requestId = crypto.randomUUID();

    await client.install({
      packageId: "rhino",
      requestId,
      expectedRevision: rhino.revision,
    });
    expect(invokeImpl).toHaveBeenLastCalledWith("install_plugin", {
      request: {
        packageId: "rhino",
        requestId,
        expectedRevision: rhino.revision,
      },
    });

    await expect(
      client.install({
        packageId: "rhino",
        requestId,
        expectedRevision: rhino.revision,
        softwareIdentity: "not-valid-for-rhino",
      } as never),
    ).rejects.toEqual({ category: "contractViolation" });

    invokeImpl.mockResolvedValueOnce(rhino);
    await client.refresh("rhino");
    expect(invokeImpl).toHaveBeenLastCalledWith("refresh_plugin", {
      request: { packageId: "rhino" },
    });

    invokeImpl.mockResolvedValueOnce(rhino);
    await client.retry({
      packageId: "rhino",
      requestId,
      expectedRevision: rhino.revision,
    });
    expect(invokeImpl).toHaveBeenLastCalledWith("retry_plugin", {
      request: {
        packageId: "rhino",
        requestId,
        expectedRevision: rhino.revision,
      },
    });
  });

  it("delivers only complete package-aware lifecycle hints", async () => {
    let handler: ((event: { payload: unknown }) => void) | undefined;
    const listener = jest.fn();
    const client = createPluginHostClient({
      isTauriRuntime: () => true,
      listenImpl: jest.fn(async (_event, callback) => {
        handler = callback as (event: { payload: unknown }) => void;
        return () => undefined;
      }) as never,
    });
    await client.subscribe(listener);

    handler?.({ payload: { revision: 0, secret: "must-not-pass" } });
    handler?.({ payload: { revision: 2, connectorInstanceId: "rfem-1" } });
    handler?.({ payload: { packageId: "unknown", revision: 2 } });
    handler?.({ payload: { packageId: "rhino", revision: 2 } });
    expect(listener).toHaveBeenCalledTimes(1);
    expect(listener).toHaveBeenCalledWith({ packageId: "rhino", revision: 2 });
  });

  it("keeps browser fixtures limited to safe public two-package states", async () => {
    const client = createPluginHostClient({ isTauriRuntime: () => false });
    const publicStates = await client.list();
    const forbidden = new Set([
      "token",
      "bridgeToken",
      "processId",
      "canonicalPath",
      "path",
      "port",
      "workspaceId",
      "workspacePath",
      "filePath",
      "instanceSelector",
      "tools",
      "inputSchema",
      "outputSchema",
    ]);

    expect(
      unsafeKeys(publicStates)
        .filter((key) => forbidden.has(key))
        .sort(),
    ).toEqual([]);
  });

  it("enables deterministic two-package mutation only through the E2E alias", async () => {
    const client = createE2EPluginHostClient();
    const initial = await client.list();
    expect(initial.map((plugin) => plugin.packageId)).toEqual([
      "dlubal-rfem",
      "rhino",
    ]);

    const rhino = initial.find((plugin) => plugin.packageId === "rhino")!;
    const operation = await client.install({
      packageId: "rhino",
      requestId: crypto.randomUUID(),
      expectedRevision: rhino.revision,
    });
    expect(operation.state).toBe("queued");
    let latest = operation;
    for (let attempt = 0; attempt < 20; attempt += 1) {
      await new Promise((resolve) => setTimeout(resolve, 25));
      latest = await client.getOperation(operation.operationId);
      if (latest.state === "succeeded") break;
    }
    expect(latest.state).toBe("succeeded");
    const installed = await client.get("rhino");
    expect(installed.detail.kind).toBe("rhino");
    expect(installed.detail.installationState).toBe("activationPending");
    expect(
      unsafeKeys(await client.list()).filter((key) =>
        [
          "token",
          "bridgeToken",
          "processId",
          "canonicalPath",
          "path",
          "port",
          "workspaceId",
          "workspacePath",
          "filePath",
          "instanceSelector",
          "tools",
          "inputSchema",
          "outputSchema",
        ].includes(key),
      ),
    ).toEqual([]);
  });
});
