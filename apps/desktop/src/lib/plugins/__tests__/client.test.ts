import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import { createPluginHostClient } from "@/lib/plugins/client";

describe("plugin Host client", () => {
  it("shows the immutable catalog in an ordinary browser and closes mutations", async () => {
    const client = createPluginHostClient({ isTauriRuntime: () => false });

    await expect(client.list()).resolves.toEqual(browserPluginCatalog);
    await expect(
      client.start({
        requestId: crypto.randomUUID(),
        connectorInstanceId: "dlubal-rfem-default",
        expectedRevision: 1,
      }),
    ).rejects.toEqual({ category: "nativeUnavailable" });
  });

  it("uses exact Tauri command arguments and validates responses", async () => {
    const invokeImpl = jest.fn(
      async (): Promise<unknown> => browserPluginCatalog,
    );
    const client = createPluginHostClient({
      isTauriRuntime: () => true,
      invokeImpl: invokeImpl as never,
    });

    await expect(client.list()).resolves.toEqual(browserPluginCatalog);
    expect(invokeImpl).toHaveBeenCalledWith("list_plugins", {});

    invokeImpl.mockResolvedValueOnce([{ packageId: "dlubal-rfem" }]);
    await expect(client.list()).rejects.toEqual({
      category: "contractViolation",
    });
  });

  it("delivers only validated lifecycle refresh hints", async () => {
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
    expect(listener).toHaveBeenCalledTimes(1);
    expect(listener).toHaveBeenCalledWith({
      revision: 2,
      connectorInstanceId: "rfem-1",
    });
  });
});
