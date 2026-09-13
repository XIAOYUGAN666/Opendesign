import { act, renderHook, waitFor } from "@testing-library/react";

import { usePluginLifecycle } from "@/hooks/use-plugin-lifecycle";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";

describe("usePluginLifecycle", () => {
  it("refetches authoritative state after a lifecycle hint", async () => {
    let hint: (() => void) | undefined;
    const list = jest
      .fn()
      .mockResolvedValueOnce(browserPluginCatalog)
      .mockResolvedValueOnce([
        {
          ...browserPluginCatalog[0],
          revision: 2,
          installationState: "installed",
        },
      ]);
    const client: PluginHostClient = {
      list,
      get: jest.fn(),
      install: jest.fn(),
      setSecret: jest.fn(),
      deleteSecret: jest.fn(),
      start: jest.fn(),
      stop: jest.fn(),
      reassignPort: jest.fn(),
      uninstall: jest.fn(),
      subscribe: jest.fn(async (listener) => {
        hint = () => listener({ revision: 2 });
        return () => undefined;
      }),
    };

    const { result } = renderHook(() => usePluginLifecycle(client));
    await waitFor(() => expect(result.current.state.phase).toBe("ready"));
    act(() => hint?.());
    await waitFor(() => expect(list).toHaveBeenCalledTimes(2));
    await waitFor(() =>
      expect(
        result.current.state.phase === "ready"
          ? result.current.state.plugins[0]?.revision
          : 0,
      ).toBe(2),
    );
  });
});
