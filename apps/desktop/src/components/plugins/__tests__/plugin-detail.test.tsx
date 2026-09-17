import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PluginDetail } from "@/components/plugins/plugin-detail";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";

describe("PluginDetail", () => {
  it("submits only the manually entered key and clears the input", async () => {
    const user = userEvent.setup();
    const setSecret = jest.fn(async () => undefined);
    const onRefresh = jest.fn(async () => undefined);
    const plugin = {
      ...browserPluginCatalog[0],
      connectorInstanceId: `ci_${"b".repeat(32)}`,
      installationState: "installed" as const,
      softwareState: "compatible" as const,
      detectedSoftware: [
        {
          safeIdentity: "rfem-6.14.0013.249-x86_64",
          product: "RFEM",
          architecture: "x86_64",
          compatibility: "compatible" as const,
          displayName: "Dlubal RFEM 6",
          exactBuild: "6.14.0013.249",
        },
      ],
    };
    const client = { setSecret } as unknown as PluginHostClient;

    render(
      <PluginDetail
        client={client}
        nativeRuntime
        onRefresh={onRefresh}
        plugin={plugin}
      />,
    );
    const input = screen.getByLabelText("Dlubal API 密钥", {
      selector: "input",
    });
    expect(input).toHaveAttribute("type", "password");
    expect(input).toHaveValue("");

    await user.type(input, "manual-test-key");
    await user.click(screen.getByRole("button", { name: "保存" }));

    await waitFor(() => expect(input).toHaveValue(""));
    expect(setSecret).toHaveBeenCalledWith(
      expect.objectContaining({
        connectorInstanceId: plugin.connectorInstanceId,
        expectedRevision: plugin.revision,
        value: "manual-test-key",
      }),
    );
    expect(onRefresh).toHaveBeenCalledTimes(1);
  });

  it("explains a failed release download in the operation status", async () => {
    const user = userEvent.setup();
    const install = jest.fn().mockRejectedValue({ category: "downloadFailed" });
    const plugin = {
      ...browserPluginCatalog[0],
      installationState: "notInstalled" as const,
      softwareState: "compatible" as const,
      detectedSoftware: [
        {
          safeIdentity: "rfem-6.14.0013.249-x86_64",
          product: "RFEM",
          architecture: "x86_64",
          compatibility: "compatible" as const,
          displayName: "Dlubal RFEM 6",
          exactBuild: "6.14.0013.249",
        },
      ],
    };
    render(
      <PluginDetail
        client={{ install } as unknown as PluginHostClient}
        nativeRuntime
        onRefresh={jest.fn(async () => undefined)}
        plugin={plugin}
      />,
    );

    await user.click(screen.getByRole("button", { name: "安装" }));

    const status = await screen.findByText(/^操作未完成：/u);
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveTextContent("release-assets.githubusercontent.com");
    expect(status).not.toHaveTextContent("downloadFailed");
  });

  it("offers force stop only after graceful drain reports a busy connector", async () => {
    const user = userEvent.setup();
    const stop = jest
      .fn()
      .mockRejectedValueOnce({ category: "pluginBusy" })
      .mockResolvedValueOnce(undefined);
    const plugin = {
      ...browserPluginCatalog[0],
      connectorInstanceId: `ci_${"c".repeat(32)}`,
      installationState: "installed" as const,
      processState: "running" as const,
      credentialConfigured: true,
    };
    render(
      <PluginDetail
        client={{ stop } as unknown as PluginHostClient}
        nativeRuntime
        onRefresh={jest.fn(async () => undefined)}
        plugin={plugin}
      />,
    );

    expect(
      screen.queryByRole("button", { name: "强制停止" }),
    ).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "停止" }));
    expect(
      await screen.findByRole("button", { name: "强制停止" }),
    ).toBeVisible();
    await user.click(screen.getByRole("button", { name: "强制停止" }));
    expect(stop).toHaveBeenLastCalledWith(
      expect.objectContaining({ mode: "force" }),
    );
  });
});
