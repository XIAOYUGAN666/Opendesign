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
  const verifyConnection = jest.fn();
  const client = fake({ setConfiguration, getConfiguration, verifyConnection });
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
  expect(verifyConnection).not.toHaveBeenCalled();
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
