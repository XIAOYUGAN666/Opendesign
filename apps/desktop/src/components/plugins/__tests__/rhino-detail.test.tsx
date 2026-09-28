import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";
import {
  pluginLifecycleMessage,
  pluginOperationMessage,
} from "@/lib/plugins/plugin-error-guidance";
import type {
  PluginError,
  PluginViewV1,
} from "@/lib/plugins/generated/host-contract";

type RhinoUiState =
  | "notInstalled"
  | "activationPending"
  | "waitingForRhino"
  | "connecting"
  | "ready"
  | "repairRequired";

function rhinoAt(state: RhinoUiState, error?: PluginError): PluginViewV1 {
  const base = browserPluginCatalog.find(
    (plugin) => plugin.packageId === "rhino",
  );
  if (!base || base.detail.kind !== "rhino") {
    throw new Error("Rhino fixture is missing");
  }
  const isNotInstalled = state === "notInstalled";
  const isReady = state === "ready";
  const installationState =
    state === "activationPending" || state === "repairRequired"
      ? state
      : isNotInstalled
        ? "notInstalled"
        : "installed";
  return {
    ...base,
    connectorInstanceId: isNotInstalled ? null : `ci_${"f".repeat(32)}`,
    generation: isReady ? 7 : null,
    pluginVersion: isNotInstalled ? null : "0.1.0",
    ...(error ? { error } : {}),
    detail: {
      ...base.detail,
      softwareState: isNotInstalled ? "notDetected" : "compatible",
      installationState,
      connectionState:
        state === "connecting"
          ? "connecting"
          : isReady
            ? "connected"
            : "waitingForRhino",
      providerState: isReady ? "running" : "stopped",
      attachmentState: isReady ? "attached" : "detached",
      nativePackageVersion: isNotInstalled ? null : "0.1.0",
      activationRequired: state === "activationPending",
      ready: isReady,
    },
  };
}

function renderRhino(
  plugin: PluginViewV1,
  client: Partial<PluginHostClient> = {},
) {
  return render(
    <PluginDetail
      client={client as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn(async () => undefined)}
      plugin={plugin}
    />,
  );
}

describe("Rhino package detail", () => {
  it.each([
    ["notInstalled", "未安装"],
    ["activationPending", pluginLifecycleMessage("activationPending")],
    ["waitingForRhino", pluginLifecycleMessage("waitingForRhino")],
    ["connecting", "正在连接"],
    ["ready", "已连接"],
    ["repairRequired", pluginLifecycleMessage("repairRequired")],
  ] as const)("shows the %s lifecycle state", (state, expected) => {
    renderRhino(rhinoAt(state));

    expect(screen.getByLabelText("Rhino 连接状态")).toHaveTextContent(expected);
    expect(screen.queryByLabelText("插件状态")).not.toBeInTheDocument();
  });

  it.each([
    "unsupportedRhinoVersion",
    "yakUnavailable",
    "nativePackageFailed",
    "bridgeRejected",
    "bridgeIncompatible",
    "providerStartFailed",
    "providerExited",
    "attachmentRejected",
    "toolCatalogMismatch",
    "resultUnknown",
  ] as PluginError[])(
    "shows safe guidance for %s without echoing the category",
    (error) => {
      renderRhino(rhinoAt("repairRequired", error));

      expect(screen.getByRole("status")).toHaveTextContent(
        pluginOperationMessage(error),
      );
      expect(
        screen.queryByText(error, { exact: true }),
      ).not.toBeInTheDocument();
    },
  );

  it("replaces an unexpected long error value with fixed safe guidance", () => {
    const unsafeValue = `C:\\Users\\person\\${"private-path-".repeat(80)}`;
    renderRhino(rhinoAt("repairRequired", unsafeValue as PluginError));

    expect(screen.getByRole("status")).toHaveTextContent(
      "操作未完成：请重试或查看插件诊断。",
    );
    expect(document.body.textContent).not.toContain(unsafeValue);
  });

  it.each([
    "notInstalled",
    "activationPending",
    "waitingForRhino",
    "connecting",
    "ready",
    "repairRequired",
  ] as const)(
    "never exposes Rhino process, endpoint, workspace or instance controls in %s",
    (state) => {
      renderRhino(rhinoAt(state));

      expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
      expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
      expect(
        screen.queryByRole("button", {
          name: /启动|停止|端口|Workspace|Workspace|文件|实例/u,
        }),
      ).not.toBeInTheDocument();
      expect(screen.queryByText(/mcpstart|mcpstop/iu)).not.toBeInTheDocument();
    },
  );

  it("submits an update as a package-scoped install intent without a software selector", async () => {
    const user = userEvent.setup();
    const install = jest.fn(
      async (request: Parameters<PluginHostClient["install"]>[0]) => {
        expect(request.packageId).toBe("rhino");
        return {
          schemaVersion: 1,
          operationId: "rhino-update-test",
          state: "completed",
          error: null,
        };
      },
    );
    const onRefresh = jest.fn(async () => undefined);
    render(
      <PluginDetail
        client={{ install } as unknown as PluginHostClient}
        nativeRuntime
        onRefresh={onRefresh}
        plugin={rhinoAt("ready")}
      />,
    );

    await user.click(screen.getByRole("button", { name: "更新 Rhino 内插件" }));

    await waitFor(() => expect(install).toHaveBeenCalledTimes(1));
    expect(install).toHaveBeenCalledWith(
      expect.objectContaining({
        packageId: "rhino",
        expectedRevision: 1,
        requestId: expect.any(String),
      }),
    );
    expect(install.mock.calls[0]?.[0]).not.toHaveProperty("softwareIdentity");
    expect(onRefresh).toHaveBeenCalled();
  });

  it("refreshes Rhino through its package-aware Host client method", async () => {
    const user = userEvent.setup();
    const refresh = jest.fn(async () => rhinoAt("waitingForRhino"));
    renderRhino(rhinoAt("waitingForRhino"), { refresh });

    await user.click(screen.getByRole("button", { name: "刷新 Rhino 状态" }));

    expect(refresh).toHaveBeenCalledWith("rhino");
  });

  it("retries recovery explicitly and presents a safe conflict message", async () => {
    const user = userEvent.setup();
    const retry = jest.fn().mockRejectedValue({ category: "revisionConflict" });
    renderRhino(rhinoAt("repairRequired"), { retry });

    await user.click(screen.getByRole("button", { name: "重试修复" }));

    expect(retry).toHaveBeenCalledWith(
      expect.objectContaining({ packageId: "rhino", expectedRevision: 1 }),
    );
    const status = await screen.findByText(
      "操作未完成：插件状态已变化，请刷新后重试。",
      {
        exact: true,
      },
    );
    expect(status).toHaveAttribute("role", "status");
  });

  it("requires an uninstall confirmation and returns focus to its trigger", async () => {
    const user = userEvent.setup();
    const uninstall = jest.fn(
      async (request: Parameters<PluginHostClient["uninstall"]>[0]) => {
        expect(request.deleteConfiguration).toBe(false);
        return rhinoAt("notInstalled");
      },
    );
    renderRhino(rhinoAt("ready"), { uninstall });
    const trigger = screen.getByRole("button", { name: "卸载" });
    trigger.focus();

    await user.click(trigger);
    expect(screen.getByRole("alertdialog")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "卸载并保留配置" }));

    await waitFor(() =>
      expect(uninstall).toHaveBeenCalledWith(
        expect.objectContaining({
          connectorInstanceId: `ci_${"f".repeat(32)}`,
          deleteConfiguration: false,
        }),
      ),
    );
    await waitFor(() => expect(trigger).toHaveFocus());
  });
});
