import { act, renderHook, waitFor } from "@testing-library/react";

import { usePluginLifecycle } from "@/hooks/use-plugin-lifecycle";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";

describe("usePluginLifecycle", () => {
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
      subscribe: jest.fn(async (listener) => {
        hint = (value) =>
          listener({ packageId: value.packageId, revision: value.revision });
        return () => undefined;
      }),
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
  });
});
