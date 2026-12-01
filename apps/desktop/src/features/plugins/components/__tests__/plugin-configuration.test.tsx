import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginConfigurationPanel } from "@/features/plugins/components/plugins/plugin-configuration-panel";
import { toast } from "@/components/ui/toast";
import type { PluginClient } from "@/features/plugins/client";
import { parsePluginSettingsActions } from "@/features/plugins/agent-client";
import type {
  PluginConfigurationV1,
  PluginViewV3,
} from "@/features/plugins/view-types";

const slot = {
  componentId: "connector",
  fieldId: "api-key",
  configured: false,
  requiredForEngineering: true,
  revision: 0,
};
const plugin: PluginViewV3 = {
  schemaVersion: 3,
  packageId: "dlubal-rfem",
  displayName: "Dlubal RFEM",
  revision: 3,
  enabled: false,
  engineeringReady: false,
  mcpReady: false,
  installationState: "installed",
  presentation: {
    name: "Dlubal RFEM",
    category: "engineering",
    iconKey: "dlubal-rfem",
  },
  secretSlots: [slot],
  softwareConnection: {
    state: "disconnected",
    reason: "credentialMissing",
    retryDisposition: "userAction",
  },
};
const configuration: PluginConfigurationV1 = {
  schemaVersion: 1,
  packageId: plugin.packageId,
  revision: 1,
  effectiveResourceRevision: 1,
  pendingApply: false,
  configurationSchema: {
    type: "object",
    title: "Dlubal RFEM",
    required: ["api-key"],
    additionalProperties: false,
    properties: {
      "api-key": {
        type: "string",
        title: "Dlubal API Key",
        format: "password",
        writeOnly: true,
        minLength: 1,
        maxLength: 4096,
      },
    },
  },
  ordinarySchema: { type: "object", additionalProperties: false },
  values: {},
  secretSlots: [slot],
};

it("renders declared instances and sends native command arguments without saving preferences", async () => {
  const user = userEvent.setup();
  const declaration = parsePluginSettingsActions({
    connectionLabel: "连接",
    commandsLabel: "原生命令",
    statusAction: "status",
    locateAction: { id: "locate", label: "定位窗口" },
    fields: [{ id: "port", label: "监听端口" }],
    clientFields: [],
    toolSettings: [],
    commands: [
      {
        id: "mcpstart",
        label: "mcpstart",
        timeoutSeconds: 30,
        arguments: [
          {
            id: "port",
            type: "integer",
            label: "Port",
            default: 0,
            minimum: 0,
            maximum: 65535,
          },
        ],
      },
    ],
  });
  const { client } = host();
  client.getConfiguration.mockResolvedValue({
    ...configuration,
    settingsActions: declaration,
  });
  const result = {
    type: "completed" as const,
    message: null,
    reason: null,
    output: null,
    items: null,
  };
  const runSettingsAction = jest.fn(
    async (_: string, request: { action: string }) => ({
      ...result,
      ...(request.action === "status"
        ? {
            items: [
              {
                id: "instance-1",
                label: "测试模型.3dm",
                primary: true,
                clients: [],
                actionsAvailable: true,
                fields: { port: 1999 },
              },
            ],
          }
        : { output: "RhinoMCP server started.\nReady." }),
    }),
  );
  const setConfiguration = jest.fn();
  render(
    <PluginConfigurationPanel
      plugin={plugin}
      client={
        {
          ...client,
          runSettingsAction,
          setConfiguration,
        } as unknown as PluginClient
      }
      initialIntent={null}
      onInitialIntentConsumed={() => {}}
      open
      hideTrigger
    />,
  );
  expect(await screen.findByText("测试模型.3dm")).toBeVisible();
  expect(screen.getByText("1999")).toBeVisible();
  await user.click(screen.getByRole("tab", { name: "原生命令" }));
  await user.click(screen.getByRole("button", { name: "mcpstart" }));
  const port = screen.getByRole("spinbutton", { name: "Port" });
  await user.clear(port);
  await user.type(port, "2000");
  await user.click(screen.getByRole("button", { name: "运行" }));
  expect(runSettingsAction).toHaveBeenLastCalledWith(plugin.packageId, {
    action: "mcpstart",
    instanceId: "instance-1",
    arguments: { port: 2000 },
  });
  expect(screen.getByLabelText("命令输出").textContent).toBe(
    "RhinoMCP server started.\nReady.",
  );
  expect(setConfiguration).not.toHaveBeenCalled();
  expect(
    screen.queryByRole("button", { name: "保存" }),
  ).not.toBeInTheDocument();
});

function host() {
  let view = plugin;
  let config = configuration;
  const client = {
    get: jest.fn(async () => view),
    getConfiguration: jest.fn(async () => config),
    setSecret: jest.fn(
      async (request: Parameters<PluginClient["setSecret"]>[0]) => {
        const savedSlot = {
          ...slot,
          configured: true,
          revision: slot.revision + 1,
        };
        config = {
          ...config,
          revision: config.revision + 1,
          secretSlots: [savedSlot],
        };
        view = {
          ...view,
          revision: view.revision + 1,
          secretSlots: [savedSlot],
        };
        expect(request.value).toBe("test-secret-value");
        return view;
      },
    ),
    deleteSecret: jest.fn(async () => {
      const removedSlot = { ...slot, revision: slot.revision + 1 };
      config = {
        ...config,
        revision: config.revision + 1,
        secretSlots: [removedSlot],
      };
      view = {
        ...view,
        revision: view.revision + 1,
        secretSlots: [removedSlot],
      };
      return view;
    }),
    connect: jest.fn(async () => view),
  };
  return { client, current: () => view };
}

it("saves a secret without connecting, verifying or exposing its value", async () => {
  const user = userEvent.setup();
  const { client, current } = host();
  const consumed = jest.fn();
  render(
    <PluginConfigurationPanel
      plugin={plugin}
      client={client as unknown as PluginClient}
      initialIntent={null}
      onInitialIntentConsumed={consumed}
    />,
  );
  await user.click(
    await screen.findByRole("button", { name: "设置 Dlubal API Key" }),
  );
  const dialog = screen.getByRole("dialog", { name: "Dlubal RFEM 设置" });
  await user.type(screen.getByLabelText("Dlubal API Key"), "test-secret-value");
  await user.click(screen.getByRole("button", { name: "保存" }));
  await waitFor(() => expect(client.setSecret).toHaveBeenCalledTimes(1));
  expect(client.connect).not.toHaveBeenCalled();
  expect(JSON.stringify(current())).not.toContain("test-secret-value");
  expect(screen.getByLabelText("Dlubal API Key")).toHaveValue("");
  expect(dialog).toBeVisible();
  expect(consumed).not.toHaveBeenCalled();
});

it("shows the diagnostic once as a notification scoped to the settings dialog", async () => {
  const user = userEvent.setup();
  const { client } = host();
  const add = jest.spyOn(toast, "add").mockReturnValue("diagnostic-notice");
  const close = jest.spyOn(toast, "close").mockImplementation(() => {});
  client.getConfiguration.mockResolvedValue({
    ...configuration,
    diagnosticsAvailable: true,
    secretSlots: [{ ...slot, configured: true }],
  });
  const diagnose = jest.fn(async () => ({
    type: "failed" as const,
    message: "RFEM API Service 连接未通过验证。",
  }));
  render(
    <PluginConfigurationPanel
      plugin={plugin}
      client={{ ...client, diagnose } as unknown as PluginClient}
      initialIntent={null}
      onInitialIntentConsumed={jest.fn()}
    />,
  );
  await user.click(
    await screen.findByRole("button", { name: /Dlubal API Key/ }),
  );
  await user.click(screen.getByRole("button", { name: "保存" }));
  await waitFor(() =>
    expect(add).toHaveBeenCalledWith({
      title: "RFEM API Service 连接未通过验证。",
      type: "error",
    }),
  );
  expect(
    screen.queryByText("RFEM API Service 连接未通过验证。"),
  ).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "取消" }));
  expect(close).toHaveBeenCalledWith("diagnostic-notice");
  expect(diagnose).toHaveBeenCalledWith(plugin.packageId);
  expect(client.setSecret).not.toHaveBeenCalled();
  add.mockRestore();
  close.mockRestore();
});

it("ignores diagnostics that complete after settings has closed", async () => {
  const user = userEvent.setup();
  const { client } = host();
  client.getConfiguration.mockResolvedValue({
    ...configuration,
    diagnosticsAvailable: true,
    secretSlots: [{ ...slot, configured: true }],
  });
  let settle!: (result: { type: "failed"; message: string }) => void;
  const diagnostic = new Promise<{ type: "failed"; message: string }>(
    (resolve) => {
      settle = resolve;
    },
  );
  const diagnose = jest.fn(() => diagnostic);
  const add = jest.spyOn(toast, "add");
  render(
    <PluginConfigurationPanel
      plugin={plugin}
      client={{ ...client, diagnose } as unknown as PluginClient}
      initialIntent={null}
      onInitialIntentConsumed={jest.fn()}
    />,
  );
  await user.click(
    await screen.findByRole("button", { name: /Dlubal API Key/ }),
  );
  await user.click(screen.getByRole("button", { name: "保存" }));
  await waitFor(() => expect(diagnose).toHaveBeenCalledTimes(1));
  await user.click(screen.getByRole("button", { name: "取消" }));
  await act(async () => settle({ type: "failed", message: "迟到的诊断" }));
  expect(add).not.toHaveBeenCalled();
  expect(screen.queryByText("迟到的诊断")).not.toBeInTheDocument();
  add.mockRestore();
});

it("reloads the settings capability after an update even when preference revision is unchanged", async () => {
  const { client } = host();
  const renderPanel = (pluginVersion: string) => (
    <PluginConfigurationPanel
      client={client as unknown as PluginClient}
      plugin={{ ...plugin, pluginVersion }}
      initialIntent={null}
      onInitialIntentConsumed={jest.fn()}
    />
  );
  const { rerender } = render(renderPanel("0.1.4"));
  await waitFor(() => expect(client.getConfiguration).toHaveBeenCalledTimes(1));
  rerender(renderPanel("0.1.5"));
  await waitFor(() => expect(client.getConfiguration).toHaveBeenCalledTimes(2));
});

it("keeps a settings dialog and its draft while a preference revision refreshes", async () => {
  const { client } = host();
  const panel = (revision: number) => (
    <PluginConfigurationPanel
      plugin={{ ...plugin, revision }}
      client={client as unknown as PluginClient}
      initialIntent={null}
      onInitialIntentConsumed={jest.fn()}
    />
  );
  const view = render(panel(plugin.revision));
  const user = userEvent.setup();
  await user.click(
    await screen.findByRole("button", { name: "设置 Dlubal API Key" }),
  );
  const dialog = screen.getByRole("dialog");
  const input = screen.getByLabelText("Dlubal API Key");
  await user.type(input, "draft-value");
  view.rerender(panel(plugin.revision + 1));
  await waitFor(() => expect(client.getConfiguration).toHaveBeenCalledTimes(2));
  expect(screen.getByRole("dialog")).toBe(dialog);
  expect(input).toHaveFocus();
  expect(input).toHaveValue("draft-value");
});

it("leaves connection state unchanged when the credential write is refused", async () => {
  const user = userEvent.setup();
  const { client, current } = host();
  client.setSecret.mockRejectedValueOnce({ category: "pluginBusy" });
  render(
    <PluginConfigurationPanel
      plugin={plugin}
      client={client as unknown as PluginClient}
      initialIntent={null}
      onInitialIntentConsumed={jest.fn()}
    />,
  );
  await user.click(
    await screen.findByRole("button", { name: "设置 Dlubal API Key" }),
  );
  await user.type(screen.getByLabelText("Dlubal API Key"), "test-secret-value");
  await user.click(screen.getByRole("button", { name: "保存" }));
  expect(await screen.findByText(/现有任务仍在使用插件/u)).toBeVisible();
  expect(client.connect).not.toHaveBeenCalled();
  expect(current().softwareConnection).toEqual(plugin.softwareConnection);
});

it("opens the existing configuration dialog for an explicit install intent", async () => {
  const user = userEvent.setup();
  const consumed = jest.fn();
  render(
    <PluginConfigurationPanel
      plugin={plugin}
      client={host().client as unknown as PluginClient}
      initialIntent={{
        packageId: plugin.packageId,
        installOperationId: "install-operation",
        requestId: "install-request",
      }}
      onInitialIntentConsumed={consumed}
    />,
  );
  expect(
    await screen.findByRole("dialog", { name: "Dlubal RFEM 设置" }),
  ).toBeVisible();
  await waitFor(() => expect(consumed).toHaveBeenCalledTimes(1));
  await user.click(screen.getByRole("button", { name: "取消" }));
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
});

it("configured_empty_key_uses_the_saved_credential_without_secret_writes", async () => {
  const configured = { ...slot, configured: true };
  const { client: base } = host();
  const client = {
    ...base,
    get: jest.fn().mockResolvedValue({ ...plugin, secretSlots: [configured] }),
    getConfiguration: jest
      .fn()
      .mockResolvedValue({ ...configuration, secretSlots: [configured] }),
  };
  render(
    <PluginConfigurationPanel
      plugin={{ ...plugin, secretSlots: [configured] }}
      client={client as unknown as PluginClient}
      initialIntent={null}
      onInitialIntentConsumed={jest.fn()}
    />,
  );
  await userEvent.click(
    await screen.findByRole("button", { name: "更换 Dlubal API Key" }),
  );
  expect(
    screen.getByPlaceholderText("留空以继续使用已保存的 API Key"),
  ).toHaveValue("");
  await userEvent.click(screen.getByRole("button", { name: /保存/ }));
  expect(await screen.findByText("设置已保存")).toBeVisible();
  expect(client.get).toHaveBeenCalled();
  expect(client.setSecret).not.toHaveBeenCalled();
  expect(client.deleteSecret).not.toHaveBeenCalled();
});
