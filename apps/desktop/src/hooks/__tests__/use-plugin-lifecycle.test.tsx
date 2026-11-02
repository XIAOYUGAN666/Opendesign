import { act, renderHook, waitFor } from "@testing-library/react";
import { usePluginLifecycle } from "@/hooks/use-plugin-lifecycle";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";
const deferred = <T,>() => {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => {
    resolve = r;
  });
  return { promise, resolve };
};
const fake = (parts: Partial<PluginHostClient> = {}) =>
  ({
    list: jest.fn().mockResolvedValue(browserPluginCatalog),
    subscribe: jest.fn().mockResolvedValue(() => undefined),
    subscribeOperations: jest.fn().mockResolvedValue(() => undefined),
    ...parts,
  }) as unknown as PluginHostClient;

it.each(["pluginBusy", "storageUnavailable"] as const)(
  "retries a hydrated %s uninstall through Host without reconstructing its original request",
  async (error) => {
    const operation = {
      schemaVersion: 3 as const,
      packageId: "rhino",
      operationId: crypto.randomUUID(),
      kind: "uninstall" as const,
      state: "failed" as const,
      stage: "removing" as const,
      revision: 3,
      canCancel: false,
      cancelRequested: false,
      startedAtMs: 1,
      updatedAtMs: 2,
      error,
    };
    const plugin = {
      ...browserPluginCatalog[1],
      revision: 84,
      operationId: operation.operationId,
    };
    const retry = jest.fn().mockResolvedValue(plugin);
    const uninstall = jest.fn();
    const client = fake({
      list: jest.fn().mockResolvedValue([plugin]),
      get: jest.fn().mockResolvedValue(plugin),
      getOperation: jest.fn().mockResolvedValue(operation),
      retry,
      uninstall,
    });
    const { result, rerender } = renderHook(
      ({ current }) => usePluginLifecycle(current),
      { initialProps: { current: client } },
    );
    await waitFor(() =>
      expect(result.current.operations.rhino).toEqual(operation),
    );
    expect(result.current.canRetryUninstall(operation.operationId)).toBe(true);
    await act(async () => {
      await result.current.retryUninstall(operation.operationId);
    });
    expect(retry).toHaveBeenCalledWith({
      packageId: "rhino",
      expectedRevision: 84,
      requestId: expect.any(String),
    });
    expect(uninstall).not.toHaveBeenCalled();
    const replacementRetry = jest.fn();
    rerender({ current: fake({ retry: replacementRetry }) });
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));
    expect(result.current.canRetryUninstall(operation.operationId)).toBe(false);
    await expect(
      result.current.retryUninstall(operation.operationId),
    ).rejects.toEqual({ category: "resultUnknown" });
    expect(replacementRetry).not.toHaveBeenCalled();
  },
);

it("does not offer an unknown engineering outcome as a busy uninstall retry", async () => {
  const operation = {
    schemaVersion: 3 as const,
    packageId: "rhino",
    operationId: crypto.randomUUID(),
    kind: "uninstall" as const,
    state: "failed" as const,
    stage: "removing" as const,
    revision: 3,
    canCancel: false,
    cancelRequested: false,
    startedAtMs: 1,
    updatedAtMs: 2,
    error: "resultUnknown" as const,
  };
  const plugin = {
    ...browserPluginCatalog[1],
    operationId: operation.operationId,
  };
  const retry = jest.fn();
  const client = fake({
    list: jest.fn().mockResolvedValue([plugin]),
    getOperation: jest.fn().mockResolvedValue(operation),
    retry,
  });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() =>
    expect(result.current.operations.rhino).toEqual(operation),
  );
  expect(result.current.canRetryUninstall(operation.operationId)).toBe(false);
  await expect(
    result.current.retryUninstall(operation.operationId),
  ).rejects.toEqual({ category: "resultUnknown" });
  expect(retry).not.toHaveBeenCalled();
});

it("merges concurrent package reads against latest state and ignores older revisions", async () => {
  const first = deferred<(typeof browserPluginCatalog)[number]>();
  const second = deferred<(typeof browserPluginCatalog)[number]>();
  const get = jest
    .fn()
    .mockReturnValueOnce(first.promise)
    .mockReturnValueOnce(second.promise);
  const client = fake({ get });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  let a!: Promise<void>;
  let b!: Promise<void>;
  act(() => {
    a = result.current.refresh("dlubal-rfem");
    b = result.current.refresh("rhino");
  });
  await act(async () => {
    second.resolve({ ...browserPluginCatalog[1], revision: 4 });
    await b;
  });
  await act(async () => {
    first.resolve({ ...browserPluginCatalog[0], revision: 3 });
    await a;
  });
  expect(result.current.state).toMatchObject({
    plugins: [{ revision: 3 }, { revision: 4 }],
  });
});
it("ignores a response from a replaced client", async () => {
  const old = deferred<typeof browserPluginCatalog>();
  const client = fake({ list: jest.fn().mockReturnValue(old.promise) });
  const next = fake({
    list: jest
      .fn()
      .mockResolvedValue([{ ...browserPluginCatalog[0], revision: 9 }]),
  });
  const { result, rerender } = renderHook(
    ({ current }) => usePluginLifecycle(current),
    { initialProps: { current: client } },
  );
  await waitFor(() => expect(client.list).toHaveBeenCalled());
  rerender({ current: next });
  await waitFor(() =>
    expect(result.current.state).toMatchObject({ plugins: [{ revision: 9 }] }),
  );
  await act(async () => old.resolve(browserPluginCatalog));
  expect(result.current.state).toMatchObject({ plugins: [{ revision: 9 }] });
});

it("reads configuration once after an unknown write without replaying or verifying", async () => {
  const configuration = {
    schemaVersion: 1,
    packageId: "rhino",
    revision: 3,
    configurationSchema: {},
    ordinarySchema: {},
    values: {},
    secretSlots: [],
    pendingApply: true,
    effectiveResourceRevision: 1,
  };
  const setConfiguration = jest
    .fn()
    .mockRejectedValue({ category: "resultUnknown" });
  const getConfiguration = jest.fn().mockResolvedValue(configuration);
  const connect = jest.fn();
  const client = fake({ setConfiguration, getConfiguration, connect });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  const request = {
    packageId: "rhino",
    requestId: crypto.randomUUID(),
    expectedRevision: 2,
    values: {},
  };
  let saved: unknown;
  await act(async () => {
    saved = await result.current.saveConfiguration(request);
  });
  expect(saved).toEqual({ configuration, outcome: "unconfirmed" });
  expect(setConfiguration).toHaveBeenCalledTimes(1);
  expect(getConfiguration).toHaveBeenCalledTimes(1);
  expect(connect).not.toHaveBeenCalled();
});
it("preserves unknown outcome when configuration readback fails", async () => {
  const client = fake({
    setConfiguration: jest
      .fn()
      .mockRejectedValue({ category: "resultUnknown" }),
    getConfiguration: jest
      .fn()
      .mockRejectedValue({ category: "hostUnavailable" }),
  });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  await expect(
    result.current.saveConfiguration({
      packageId: "rhino",
      requestId: crypto.randomUUID(),
      expectedRevision: 1,
      values: {},
    }),
  ).rejects.toEqual({ category: "resultUnknown" });
});

it("isolates operation revisions and ignores a late terminal operation", async () => {
  const client = fake({
    get: jest.fn().mockResolvedValue({
      ...browserPluginCatalog[0],
      packageId: "third-plugin",
      operationId: "new",
    }),
  });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  const old = {
    schemaVersion: 3,
    packageId: "third-plugin",
    operationId: "old",
    kind: "install" as const,
    state: "failed" as const,
    stage: "downloading" as const,
    revision: 180,
    bytesCompleted: null,
    bytesTotal: null,
    canCancel: false,
    cancelRequested: false,
    startedAtMs: 1,
    updatedAtMs: 2,
    error: null,
  };
  const next = {
    ...old,
    operationId: "new",
    state: "running" as const,
    revision: 1,
    startedAtMs: 3,
    updatedAtMs: 3,
  };
  await act(async () => {
    await result.current.registerOperation(old);
    await result.current.registerOperation(next);
    await result.current.registerOperation({
      ...old,
      revision: 181,
      updatedAtMs: 9,
    });
    await result.current.registerOperation({ ...next, revision: 1 });
  });
  expect(result.current.operations["third-plugin"]).toEqual(next);
});
it("cleans subscriptions without cancelling owner operations", async () => {
  const dispose = jest.fn();
  const cancelOperation = jest.fn();
  const client = fake({
    subscribe: jest.fn().mockResolvedValue(dispose),
    subscribeOperations: jest.fn().mockResolvedValue(dispose),
    cancelOperation,
  });
  const { unmount } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() => expect(client.subscribeOperations).toHaveBeenCalled());
  unmount();
  expect(dispose).toHaveBeenCalledTimes(2);
  expect(cancelOperation).not.toHaveBeenCalled();
});

it("rehydrates only the exact authoritative package operation", async () => {
  const plugin = { ...browserPluginCatalog[0], operationId: "known-operation" };
  const operation = {
    schemaVersion: 3,
    packageId: plugin.packageId,
    operationId: plugin.operationId,
    kind: "install" as const,
    state: "running" as const,
    stage: "downloading" as const,
    revision: 3,
    bytesCompleted: null,
    bytesTotal: null,
    canCancel: true,
    cancelRequested: false,
    startedAtMs: 1,
    updatedAtMs: 2,
    error: null,
  };
  const getOperation = jest.fn().mockResolvedValue(operation);
  const client = fake({
    list: jest.fn().mockResolvedValue([plugin]),
    getOperation,
  });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() =>
    expect(result.current.operations[plugin.packageId]).toEqual(operation),
  );
  expect(getOperation).toHaveBeenCalledWith(plugin.operationId);
});

it("rejects a configuration result superseded by a newer request", async () => {
  const first = deferred<(typeof browserPluginCatalog)[number]>();
  const setConfiguration = jest
    .fn()
    .mockReturnValueOnce(first.promise)
    .mockResolvedValue(browserPluginCatalog[1]);
  const configuration = {
    schemaVersion: 1,
    packageId: "rhino",
    revision: 3,
    configurationSchema: {},
    ordinarySchema: {},
    values: {},
    secretSlots: [],
    pendingApply: true,
    effectiveResourceRevision: 1,
  };
  const client = fake({
    setConfiguration,
    getConfiguration: jest.fn().mockResolvedValue(configuration),
    get: jest.fn().mockResolvedValue(browserPluginCatalog[1]),
  });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  const base = { packageId: "rhino", expectedRevision: 1, values: {} };
  const old = result.current
    .saveConfiguration({ ...base, requestId: "old" })
    .catch((error) => error);
  await act(async () => {
    await result.current.saveConfiguration({ ...base, requestId: "new" });
  });
  let output: unknown;
  await act(async () => {
    first.resolve(browserPluginCatalog[1]);
    output = await old;
  });
  expect(output).toEqual({ category: "requestSuperseded" });
});

it("uses the Host operation pointer when same-millisecond operations race", async () => {
  const old = {
    schemaVersion: 3,
    packageId: "rhino",
    operationId: "old",
    kind: "install" as const,
    state: "failed" as const,
    stage: "completed" as const,
    revision: 9,
    bytesCompleted: null,
    bytesTotal: null,
    canCancel: false,
    cancelRequested: false,
    startedAtMs: 1,
    updatedAtMs: 9,
    error: null,
  };
  const current = {
    ...old,
    operationId: "new",
    state: "running" as const,
    revision: 1,
    updatedAtMs: 2,
  };
  const client = fake({
    get: jest
      .fn()
      .mockResolvedValue({ ...browserPluginCatalog[1], operationId: "new" }),
  });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  await act(async () => {
    await result.current.registerOperation(current);
    await result.current.registerOperation(old);
  });
  expect(result.current.operations.rhino?.operationId).toBe("new");
});

it("ignores an older owner-pointer response even when package revision is unchanged", async () => {
  const pending = deferred<(typeof browserPluginCatalog)[number]>();
  const get = jest
    .fn()
    .mockReturnValueOnce(pending.promise)
    .mockResolvedValue({ ...browserPluginCatalog[1], operationId: "new" });
  const client = fake({ get });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  const base = {
    schemaVersion: 3,
    packageId: "rhino",
    kind: "install" as const,
    state: "running" as const,
    stage: "queued" as const,
    revision: 1,
    bytesCompleted: null,
    bytesTotal: null,
    canCancel: true,
    cancelRequested: false,
    startedAtMs: 1,
    updatedAtMs: 1,
    error: null,
  };
  const first = result.current.registerOperation({
    ...base,
    operationId: "old",
  });
  await act(async () => {
    await result.current.registerOperation({ ...base, operationId: "new" });
  });
  await act(async () => {
    pending.resolve({ ...browserPluginCatalog[1], operationId: "old" });
    await first;
  });
  expect(result.current.operations.rhino?.operationId).toBe("new");
});

it("refreshes the market only explicitly and deduplicates its own pending request", async () => {
  const response = deferred<typeof browserPluginCatalog>();
  const refreshMarketplace = jest.fn().mockReturnValue(response.promise);
  const client = fake({ refreshMarketplace });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  expect(refreshMarketplace).not.toHaveBeenCalled();
  let first!: Promise<void>;
  let second!: Promise<void>;
  act(() => {
    first = result.current.refreshMarketplace();
    second = result.current.refreshMarketplace();
  });
  expect(first).toBe(second);
  expect(refreshMarketplace).toHaveBeenCalledTimes(1);
  expect(result.current.marketplaceRefreshing).toBe(true);
  expect(result.current.quickActions).toEqual({});
  await act(async () => {
    response.resolve(browserPluginCatalog);
    await first;
  });
  expect(result.current.marketplaceRefreshing).toBe(false);
  expect(client.list).toHaveBeenCalledTimes(1);
});

it("preserves the confirmed installed catalog when an explicit market refresh fails offline", async () => {
  const installed = [
    {
      ...browserPluginCatalog[0],
      installationState: "installed" as const,
      enabled: true,
    },
  ];
  const client = fake({
    list: jest.fn().mockResolvedValue(installed),
    refreshMarketplace: jest
      .fn()
      .mockRejectedValue({ category: "downloadFailed" }),
  });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  const confirmed = result.current.state;
  await act(async () => {
    await result.current.refreshMarketplace();
  });
  expect(result.current.state).toBe(confirmed);
  expect(result.current.marketplaceError).toEqual({
    category: "downloadFailed",
  });
  expect(result.current.marketplaceRefreshing).toBe(false);
  expect(client.list).toHaveBeenCalledTimes(1);
});

it("ignores a replaced client's market reply without clearing the new client's pending request", async () => {
  const oldMarket = deferred<typeof browserPluginCatalog>();
  const newMarket = deferred<typeof browserPluginCatalog>();
  const old = fake({
    refreshMarketplace: jest.fn().mockReturnValue(oldMarket.promise),
  });
  const next = fake({
    list: jest
      .fn()
      .mockResolvedValue([{ ...browserPluginCatalog[0], revision: 9 }]),
    refreshMarketplace: jest.fn().mockReturnValue(newMarket.promise),
  });
  const { result, rerender } = renderHook(
    ({ client }) => usePluginLifecycle(client),
    { initialProps: { client: old } },
  );
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  let oldRequest!: Promise<void>;
  act(() => {
    oldRequest = result.current.refreshMarketplace();
  });
  rerender({ client: next });
  await waitFor(() =>
    expect(result.current.state).toMatchObject({ plugins: [{ revision: 9 }] }),
  );
  let newRequest!: Promise<void>;
  act(() => {
    newRequest = result.current.refreshMarketplace();
  });
  await act(async () => {
    oldMarket.resolve(browserPluginCatalog);
    await oldRequest;
  });
  expect(result.current.marketplaceRefreshing).toBe(true);
  expect(result.current.state).toMatchObject({ plugins: [{ revision: 9 }] });
  await act(async () => {
    newMarket.resolve([{ ...browserPluginCatalog[0], revision: 10 }]);
    await newRequest;
  });
  expect(result.current.marketplaceRefreshing).toBe(false);
  expect(result.current.state).toMatchObject({ plugins: [{ revision: 10 }] });
});

it("merges explicit market discovery without overwriting a newer package event read", async () => {
  const market = deferred<typeof browserPluginCatalog>();
  const client = fake({
    refreshMarketplace: jest.fn().mockReturnValue(market.promise),
    get: jest
      .fn()
      .mockResolvedValue({ ...browserPluginCatalog[0], revision: 9 }),
  });
  const { result } = renderHook(() => usePluginLifecycle(client));
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  let request!: Promise<void>;
  act(() => {
    request = result.current.refreshMarketplace();
  });
  await act(async () => {
    await result.current.refresh(browserPluginCatalog[0].packageId);
  });
  await act(async () => {
    market.resolve([
      { ...browserPluginCatalog[0], revision: 3 },
      { ...browserPluginCatalog[1], packageId: "new-engineering-fixture" },
    ]);
    await request;
  });
  expect(result.current.state).toMatchObject({
    plugins: [{ revision: 9 }, { packageId: "new-engineering-fixture" }],
  });
});

it.each([false, true])(
  "reads Host truth after an action outlives its detail, including rejection=%s",
  async (reject) => {
    const finished = deferred<void>();
    const saved = { ...browserPluginCatalog[0], revision: 7 };
    const get = jest.fn().mockResolvedValue(saved);
    const client = fake({ get });
    const { result } = renderHook(() => usePluginLifecycle(client));
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));
    const failure = { category: "connectionChanged" };
    let completion!: Promise<unknown>;
    act(() => {
      completion = result.current
        .runQuickAction(saved.packageId, async () => {
          await finished.promise;
          if (reject) throw failure;
          return "saved";
        })
        .then(
          (value) => ({ value }),
          (error) => ({ error }),
        );
    });
    expect(get).not.toHaveBeenCalled();
    expect(result.current.quickActions[saved.packageId]).toBe(true);
    let outcome: unknown;
    await act(async () => {
      finished.resolve();
      outcome = await completion;
    });
    expect(result.current.state).toMatchObject({
      plugins: expect.arrayContaining([
        expect.objectContaining({ packageId: saved.packageId, revision: 7 }),
      ]),
    });
    expect(get).toHaveBeenCalledTimes(1);
    expect(result.current.quickActions[saved.packageId]).toBe(false);
    expect(outcome).toEqual(reject ? { error: failure } : { value: "saved" });
  },
);

it("does not let an old action refresh or unlock a replacement client", async () => {
  const oldFinished = deferred<void>();
  const nextFinished = deferred<void>();
  const packageId = browserPluginCatalog[0].packageId;
  const old = fake({ get: jest.fn() });
  const next = fake({
    list: jest
      .fn()
      .mockResolvedValue([{ ...browserPluginCatalog[0], revision: 9 }]),
    get: jest
      .fn()
      .mockResolvedValue({ ...browserPluginCatalog[0], revision: 10 }),
  });
  const { result, rerender } = renderHook(
    ({ client }) => usePluginLifecycle(client),
    { initialProps: { client: old } },
  );
  await waitFor(() => expect(result.current.state.phase).toBe("ready"));
  let oldAction!: Promise<void>;
  act(() => {
    oldAction = result.current.runQuickAction(
      packageId,
      () => oldFinished.promise,
    );
  });
  rerender({ client: next });
  await waitFor(() =>
    expect(result.current.state).toMatchObject({ plugins: [{ revision: 9 }] }),
  );
  let nextAction!: Promise<void>;
  act(() => {
    nextAction = result.current.runQuickAction(
      packageId,
      () => nextFinished.promise,
    );
  });
  await act(async () => {
    oldFinished.resolve();
    await oldAction;
  });
  expect(old.get).not.toHaveBeenCalled();
  expect(next.get).not.toHaveBeenCalled();
  expect(result.current.quickActions[packageId]).toBe(true);
  await act(async () => {
    nextFinished.resolve();
    await nextAction;
  });
  expect(next.get).toHaveBeenCalledTimes(1);
  expect(result.current.state).toMatchObject({ plugins: [{ revision: 10 }] });
  expect(result.current.quickActions[packageId]).toBe(false);
});

it("projects_skill_operations_without_connector_only_get", async () => {
  const operation = {
    schemaVersion: 3,
    packageId: "skill-only",
    operationId: crypto.randomUUID(),
    kind: "install",
    state: "running",
    stage: "extracting",
    revision: 2,
    canCancel: true,
    cancelRequested: false,
    startedAtMs: 1,
    updatedAtMs: 2,
  } as const;
  const skills = {
    list: jest.fn().mockResolvedValue([]),
    listAvailable: jest.fn().mockResolvedValue([]),
    listOperations: jest.fn().mockResolvedValue([operation]),
  } as unknown as import("@/lib/plugins/local-packages").LocalPackagesClient;
  const get = jest.fn();
  const client = fake({ get });
  const { result } = renderHook(() => usePluginLifecycle(client, skills));
  await waitFor(() =>
    expect(result.current.operations["skill-only"]).toEqual(operation),
  );
  expect(get).not.toHaveBeenCalledWith("skill-only");
  await act(async () => {
    await result.current.registerSkillOperation({
      ...operation,
      revision: 3,
      state: "succeeded",
      canCancel: false,
    });
  });
  expect(get).not.toHaveBeenCalledWith("skill-only");
  expect(skills.list).toHaveBeenCalled();
});
