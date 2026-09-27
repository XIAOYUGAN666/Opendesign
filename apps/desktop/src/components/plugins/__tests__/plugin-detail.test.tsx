import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";
import type { PluginViewV1 } from "@/lib/plugins/generated/host-contract";

function rfemFixture(): PluginViewV1 {
  const base = browserPluginCatalog.find(
    (plugin) => plugin.packageId === "dlubal-rfem",
  );
  if (!base || base.detail.kind !== "dlubalRfem") {
    throw new Error("RFEM fixture is missing");
  }
  return {
    ...base,
    connectorInstanceId: `ci_${"b".repeat(32)}`,
    pluginVersion: "0.1.0",
    detail: {
      ...base.detail,
      installationState: "installed",
      softwareState: "compatible",
      credentialConfigured: false,
      detectedSoftware: {
        identities: [
          {
            safeIdentity: "rfem-6.14.0013.249-x86_64",
            product: "RFEM",
            architecture: "x86_64",
            compatibility: "compatible",
            displayName: "Dlubal RFEM 6",
            exactBuild: "6.14.0013.249",
          },
        ],
      },
    },
  };
}

function rhinoFixture(): PluginViewV1 {
  const base = browserPluginCatalog.find(
    (plugin) => plugin.packageId === "rhino",
  );
  if (!base || base.detail.kind !== "rhino") {
    throw new Error("Rhino fixture is missing");
  }
  return base;
}

describe("PluginDetail", () => {
  it("keeps the RFEM credential entry manual and clears the value after saving", async () => {
    const user = userEvent.setup();
    const setSecret = jest.fn(async () => undefined);
    const onRefresh = jest.fn(async () => undefined);
    const plugin = rfemFixture();

    render(
      <PluginDetail
        client={{ setSecret } as unknown as PluginHostClient}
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

  it("renders the Rhino package detail without RFEM credentials or process controls", () => {
    render(
      <PluginDetail
        client={{} as PluginHostClient}
        nativeRuntime={false}
        onRefresh={jest.fn(async () => undefined)}
        plugin={rhinoFixture()}
      />,
    );

    expect(screen.getByRole("heading", { name: "Rhino" })).toBeVisible();
    expect(screen.getByText("未连接", { exact: true })).toBeVisible();
    expect(screen.queryByLabelText(/API 密钥/u)).not.toBeInTheDocument();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /启动|停止|端口/u }),
    ).not.toBeInTheDocument();
  });
});
