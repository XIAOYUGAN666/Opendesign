import { act, renderHook, waitFor } from "@testing-library/react";

import { usePluginLifecycle } from "@/hooks/use-plugin-lifecycle";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";
import type { PluginOperationV2 } from "@/lib/plugins/generated/host-contract";

describe("usePluginLifecycle", () => {
  it("accepts a new operation with a lower revision and ignores late events from the old one", async () => {
    const previous: PluginOperationV2 = {
      schemaVersion: 2,
      operationId: "11111111-1111-4111-8111-111111111111",
      packageId: "rhino",
      kind: "install",
      state: "failed",
      stage: "downloading",
      revision: 188,
      bytesCompleted: 9_368_640,
      bytesTotal: 37_819_711,
      cancelRequested: false,
      canCancel: false,
      startedAtMs: 1_000,
      updatedAtMs: 2_000,
      error: "downloadFailed",
    };
    const next: PluginOperationV2 = {
      ...previous,
      operationId: "22222222-2222-4222-8222-222222222222",
      state: "queued",
      stage: "queued",
      revision: 1,
      bytesCompleted: null,
      bytesTotal: null,
      canCancel: true,
      startedAtMs: 3_000,
      updatedAtMs: 3_000,
      error: null,
    };
    let operationEvent: ((operation: PluginOperationV2) => void) | undefined;
    const plugins = browserPluginCatalog.map((plugin) =>
      plugin.packageId === "rhino"
        ? { ...plugin, operationId: previous.operationId }
        : plugin,
    );
    const client: PluginHostClient = {
      list: jest.fn(async () => plugins),
      get: jest.fn(),
      install: jest.fn(),
      setSecret: jest.fn(),
      deleteSecret: jest.fn(),
      start: jest.fn(),
      stop: jest.fn(),
      reassignPort: jest.fn(),
      uninstall: jest.fn(),
      refresh: jest.fn(),
      retry: jest.fn(),
      getOperation: jest.fn(async () => previous),
      cancelOperation: jest.fn(),
      subscribe: jest.fn(async () => () => undefined),
      subscribeOperations: jest.fn(async (listener) => {
        operationEvent = listener;
        return () => undefined;
      }),
    };

    const { result } = renderHook(() => usePluginLifecycle(client));
    await waitFor(() => {
      expect(result.current.operations.rhino?.operationId).toBe(
        previous.operationId,
      );
    });

    act(() => operationEvent?.(next));
    await waitFor(() => {
      expect(result.current.operations.rhino?.operationId).toBe(
        next.operationId,
      );
    });

    act(() => operationEvent?.({ ...previous, revision: 189 }));
    expect(result.current.operations.rhino?.operationId).toBe(next.operationId);
  });

  it("refetches only the package named by a lifecycle hint and preserves siblings", async () => {
    let hint:
      ((value: { packageId: "rhino"; revision: number }) => void) | undefined;
    const rhino = browserPluginCatalog.find(
      (item) => item.packageId === "rhino",
    )!;
    const updatedRhino = {
      ...rhino,
      revision: 2,
      detail: {
        ...rhino.detail,
        installationState: "activationPending" as const,
      },
    };
    const list = jest.fn().mockResolvedValue(browserPluginCatalog);
    const get = jest.fn(async () => updatedRhino);
    const client: PluginHostClient = {
      list,
      get,
      install: jest.fn(),
      setSecret: jest.fn(),
      deleteSecret: jest.fn(),
      start: jest.fn(),
      stop: jest.fn(),
      reassignPort: jest.fn(),
      uninstall: jest.fn(),
      refresh: jest.fn(),
      retry: jest.fn(),
      getOperation: jest.fn(),
      cancelOperation: jest.fn(),
      subscribe: jest.fn(async (listener) => {
        hint = (value) =>
          listener({ packageId: value.packageId, revision: value.revision });
        return () => undefined;
      }),
      subscribeOperations: jest.fn(async () => () => undefined),
    };

    const { result } = renderHook(() => usePluginLifecycle(client));
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));
    act(() => hint?.({ packageId: "rhino", revision: 2 }));

    await waitFor(() => expect(get).toHaveBeenCalledWith("rhino"));
    expect(list).toHaveBeenCalledTimes(1);
    await waitFor(() => {
      if (result.current.state.phase !== "ready") throw new Error("not ready");
      expect(
        result.current.state.plugins.find(
          (plugin) => plugin.packageId === "rhino",
        )?.revision,
      ).toBe(2);
    });
    expect(
      result.current.state.phase === "ready" &&
        result.current.state.plugins.find(
          (plugin) => plugin.packageId === "dlubal-rfem",
        ),
    ).toEqual(browserPluginCatalog[0]);

    let resolveAction!: () => void;
    const pendingAction = new Promise<void>((resolve) => {
      resolveAction = resolve;
    });
    let actionTask!: Promise<void>;
    act(() => {
      actionTask = result.current.runQuickAction("rhino", () => pendingAction);
    });
    await waitFor(() => expect(result.current.quickActions.rhino).toBe(true));
    await act(async () => {
      resolveAction();
      await actionTask;
    });
    await waitFor(() => expect(result.current.quickActions.rhino).toBe(false));
  });

  it("refreshes the package snapshot when an install operation succeeds", async () => {
    const rhino = browserPluginCatalog.find(
      (plugin) => plugin.packageId === "rhino",
    );
    if (!rhino || rhino.detail.kind !== "rhino") {
      throw new Error("Rhino fixture is missing");
    }
    const operation: PluginOperationV2 = {
      schemaVersion: 2,
      operationId: "33333333-3333-4333-8333-333333333333",
      packageId: "rhino",
      kind: "install",
      state: "succeeded",
      stage: "completed",
      revision: 2,
      bytesCompleted: 37_819_711,
      bytesTotal: 37_819_711,
      cancelRequested: false,
      canCancel: false,
      startedAtMs: 1_000,
      updatedAtMs: 2_000,
      error: null,
    };
    const updatedRhino = {
      ...rhino,
      revision: rhino.revision + 1,
      operationId: operation.operationId,
      pluginVersion: "0.1.0",
      detail: {
        ...rhino.detail,
        installationState: "activationPending" as const,
        nativePackageVersion: "0.1.0",
      },
    };
    let operationEvent: ((operation: PluginOperationV2) => void) | undefined;
    const get = jest.fn(async () => updatedRhino);
    const client = {
      list: jest.fn(async () => browserPluginCatalog),
      get,
      getOperation: jest.fn(async () => operation),
      subscribe: jest.fn(async () => () => undefined),
      subscribeOperations: jest.fn(async (listener) => {
        operationEvent = listener;
        return () => undefined;
      }),
    } as unknown as PluginHostClient;

    const { result } = renderHook(() => usePluginLifecycle(client));
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));
    act(() => operationEvent?.(operation));

    await waitFor(() => {
      expect(get).toHaveBeenCalledWith("rhino");
      if (result.current.state.phase !== "ready") {
        throw new Error("plugin state is not ready");
      }
      expect(
        result.current.state.plugins.find(
          (plugin) => plugin.packageId === "rhino",
        )?.detail.installationState,
      ).toBe("activationPending");
    });
  });
});
