import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginConfigurationPanel } from "@/components/plugins/plugins/plugin-configuration-panel";
import type { PluginHostClient } from "@/lib/plugins/client";
import { PluginDetailDialog } from "@/components/plugins/plugins/plugin-detail-dialog";
import { useState } from "react";
import type {
  PluginConfigurationV1,
  PluginViewV2,
} from "@/lib/plugins/generated/host-contract.v3";

const slot = {
  componentId: "provider",
  fieldId: "api-key",
  configured: false,
  requiredForEngineering: true,
  revision: 0,
  status: "missingSecret" as const,
};
const plugin: PluginViewV2 = {
  schemaVersion: 2,
  packageId: "third-package",
  displayName: "Third package",
  revision: 3,
  enabled: true,
  engineeringReady: false,
  mcpReady: false,
  installationState: "installed",
  connectionSettings: { state: "missingSecret", secretSlots: [slot] },
  presentation: {
    name: "Third package",
    category: "Engineering Design",
    iconKey: "generic",
  },
};
const configuration: PluginConfigurationV1 = {
  schemaVersion: 1,
  packageId: plugin.packageId,
  revision: 40,
  effectiveResourceRevision: 39,
  pendingApply: false,
  configurationSchema: {
    type: "object",
    title: "Dlubal RFEM",
    description:
      "RFEM 插件已安装。使用建模、计算和结果读取功能前，需要配置 Dlubal API Key。",
    additionalProperties: false,
    required: ["api-key"],
    properties: {
      "api-key": {
        type: "string",
        title: "Dlubal API Key",
        format: "password",
        writeOnly: true,
        minLength: 1,
        maxLength: 4096,
        description:
          "[Dlubal 官方 API Key 获取指南](https://apidocs.dlubal.com/access_control.html)",
      },
      units: { type: "string", title: "单位", enum: ["mm", "m"] },
    },
  },
  ordinarySchema: {
    type: "object",
    properties: { units: { type: "string", title: "单位", enum: ["mm", "m"] } },
    additionalProperties: false,
  },
  values: { units: "mm" },
  secretSlots: [slot],
};
const initialIntent = {
  packageId: plugin.packageId,
  installOperationId: "install-op",
  requestId: "install-request",
};

function host(initial = configuration) {
  let view = plugin;
  let config = initial;
  const client = {
    get: jest.fn(async () => view),
    getConfiguration: jest.fn(async () => config),
    setConfiguration: jest.fn(
      async (request: Parameters<PluginHostClient["setConfiguration"]>[0]) => {
        config = {
          ...config,
          values: request.values,
          revision: config.revision + 1,
          pendingApply: true,
        };
        view = { ...view, revision: view.revision + 1 };
        return view;
      },
    ),
    setSecret: jest.fn(
      async (request: Parameters<PluginHostClient["setSecret"]>[0]) => {
        config = {
          ...config,
          secretSlots: config.secretSlots.map((item) =>
            item.fieldId === request.fieldId
              ? {
                  ...item,
                  configured: true,
                  revision: item.revision + 1,
                  status: "storedUnverified",
                }
              : item,
          ),
        };
        view = {
          ...view,
          revision: view.revision + 1,
          connectionSettings: {
            state: "storedUnverified",
            secretSlots: config.secretSlots,
          },
        };
        return view;
      },
    ),
    deleteSecret: jest.fn(
      async (request: Parameters<PluginHostClient["deleteSecret"]>[0]) => {
        config = {
          ...config,
          secretSlots: config.secretSlots.map((item) =>
            item.fieldId === request.fieldId
              ? {
                  ...item,
                  configured: false,
                  revision: item.revision + 1,
                  status: "missingSecret",
                }
              : item,
          ),
        };
        view = {
          ...view,
          revision: view.revision + 1,
          connectionSettings: {
            state: "missingSecret",
            secretSlots: config.secretSlots,
          },
        };
        return view;
      },
    ),
    verifyConnection: jest.fn(async () => {
      view = {
        ...view,
        revision: view.revision + 1,
        connectionSettings: {
          ...view.connectionSettings,
          state: "softwareUnavailable",
        },
      };
      return view;
    }),
  };
  return client;
}
function mount(client = host(), intent: typeof initialIntent | null = null) {
  const consumed = jest.fn();
  const props = {
    plugin,
    client: client as unknown as PluginHostClient,
    initialIntent: intent,
    onInitialIntentConsumed: consumed,
  };
  return {
    ...render(<PluginConfigurationPanel {...props} />),
    client,
    consumed,
    props,
  };
}

it.each([
  ["save", "保存并验证连接", "正在保存并验证连接…", "setSecret"],
  ["verify", "验证连接", "正在验证连接…", "verifyConnection"],
  ["delete", "删除 Dlubal API Key", "正在更新凭据…", "deleteSecret"],
] as const)(
  "does not present a previous connection as the pending %s result",
  async (action, button, progress, method) => {
    const configuredSlot = {
      ...slot,
      configured: true,
      revision: 1,
      status: "storedUnverified" as const,
    };
    const client = host({ ...configuration, secretSlots: [configuredSlot] });
    const connected: PluginViewV2 = {
      ...plugin,
      engineeringReady: true,
      mcpReady: true,
      connectionSettings: { state: "connected", secretSlots: [configuredSlot] },
    };
    client.get.mockResolvedValue(connected);
    let rejectPending!: (reason: unknown) => void;
    client[method].mockImplementation(
      () =>
        new Promise((_, reject) => {
          rejectPending = reject;
        }),
    );
    render(
      <PluginConfigurationPanel
        plugin={connected}
        client={client as unknown as PluginHostClient}
        initialIntent={null}
        onInitialIntentConsumed={jest.fn()}
      />,
    );
    await userEvent.click(
      await screen.findByRole("button", { name: "连接设置" }),
    );
    expect(screen.getByText(/^已连接$/u)).toBeVisible();
    if (action === "save")
      await userEvent.type(
        screen.getByLabelText("Dlubal API Key"),
        "fixture-only-key",
      );
    await userEvent.click(screen.getByRole("button", { name: button }));
    await waitFor(() => expect(client[method]).toHaveBeenCalledTimes(1));
    try {
      expect(screen.getByText(progress)).toBeVisible();
      expect(screen.queryByText(/^已连接$/u)).not.toBeInTheDocument();
    } finally {
      await act(async () => {
        rejectPending({ category: "pluginBusy" });
      });
    }
    expect(await screen.findByText(/现有任务仍在使用插件/u)).toBeVisible();
    expect(screen.getByText(/^已连接$/u)).toBeVisible();
    expect(screen.getByLabelText("Dlubal API Key")).toHaveValue("");
    expect(client[method]).toHaveBeenCalledTimes(1);
  },
);

it("test_preview_configurable_before_connection", async () => {
  mount();
  expect(await screen.findByRole("combobox", { name: "单位" })).toHaveValue(
    "mm",
  );
  expect(screen.getByRole("button", { name: "保存普通配置" })).toBeEnabled();
});
it("test_ordinary_config_saved_for_next_run", async () => {
  const { client } = mount();
  await userEvent.selectOptions(
    await screen.findByRole("combobox", { name: "单位" }),
    "m",
  );
  await userEvent.click(screen.getByRole("button", { name: "保存普通配置" }));
  await waitFor(() =>
    expect(client.setConfiguration).toHaveBeenCalledWith({
      packageId: plugin.packageId,
      expectedRevision: 3,
      requestId: expect.any(String),
      values: { units: "m" },
    }),
  );
  expect(
    await screen.findByText("普通配置已保存，下一新任务生效。"),
  ).toBeVisible();
  expect(screen.getByText(/等待现有任务/u)).toBeVisible();
  expect(client.setSecret).not.toHaveBeenCalled();
});
it("test_first_install_dialog_copy_and_later_keeps_enabled", async () => {
  const view = mount(host(), initialIntent);
  expect(
    await screen.findByRole("dialog", { name: "配置 Dlubal RFEM" }),
  ).toBeVisible();
  expect(
    screen.getByText(
      "RFEM 插件已安装。使用建模、计算和结果读取功能前，需要配置 Dlubal API Key。",
    ),
  ).toBeVisible();
  expect(
    screen.getByRole("link", { name: "Dlubal 官方 API Key 获取指南" }),
  ).toHaveAttribute("href", "https://apidocs.dlubal.com/access_control.html");
  expect(view.consumed).toHaveBeenCalledTimes(1);
  await userEvent.click(screen.getByRole("button", { name: "稍后设置" }));
  view.rerender(<PluginConfigurationPanel {...view.props} />);
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
  expect(view.client.setConfiguration).not.toHaveBeenCalled();
  expect(plugin.enabled).toBe(true);
});
it("test_secret_is_write_only_and_cleared", async () => {
  const { client } = mount(host(), initialIntent);
  const input = await screen.findByLabelText("Dlubal API Key");
  expect(input).toHaveAttribute("type", "password");
  expect(input).toHaveValue("");
  await userEvent.type(input, "temporary-key");
  await userEvent.click(screen.getByRole("button", { name: "保存并验证连接" }));
  await waitFor(() =>
    expect(client.setSecret).toHaveBeenCalledWith({
      packageId: plugin.packageId,
      expectedRevision: 3,
      requestId: expect.any(String),
      fieldId: "api-key",
      value: "temporary-key",
    }),
  );
  expect(input).toHaveValue("");
  expect(document.body).not.toHaveTextContent("temporary-key");
  await waitFor(() =>
    expect(client.verifyConnection).toHaveBeenCalledWith({
      packageId: plugin.packageId,
      expectedRevision: 4,
      requestId: expect.any(String),
    }),
  );
  expect(client.get.mock.invocationCallOrder[0]).toBeLessThan(
    client.verifyConnection.mock.invocationCallOrder[0],
  );
  expect(
    await screen.findByText(
      "软件或 API 服务暂不可用，请检查软件状态及网络连接",
    ),
  ).toBeVisible();
  expect(screen.queryByText(/^已连接$/u)).not.toBeInTheDocument();
});
it("does not verify an unsaved key and clears it after a busy refusal", async () => {
  const client = host();
  client.setSecret.mockRejectedValueOnce({
    category: "pluginBusy",
    message: "DO NOT EXPOSE",
  });
  mount(client, initialIntent);
  const input = await screen.findByLabelText("Dlubal API Key");
  await userEvent.type(input, "new-key");
  await userEvent.click(screen.getByRole("button", { name: "保存并验证连接" }));
  expect(await screen.findByText(/现有任务仍在使用/u)).toBeVisible();
  expect(input).toHaveValue("");
  expect(client.verifyConnection).not.toHaveBeenCalled();
  expect(document.body).not.toHaveTextContent("DO NOT EXPOSE");
});
it("saves an empty ordinary projection even when the full schema requires a key", async () => {
  const client = host({
    ...configuration,
    ordinarySchema: {
      type: "object",
      properties: {},
      additionalProperties: false,
    },
    values: {},
  });
  mount(client);
  await userEvent.click(
    await screen.findByRole("button", { name: "保存普通配置" }),
  );
  await waitFor(() =>
    expect(client.setConfiguration).toHaveBeenCalledWith(
      expect.objectContaining({ values: {}, expectedRevision: 3 }),
    ),
  );
  expect(client.setSecret).not.toHaveBeenCalled();
});
it("rejects an overlong secret, clears the input, and makes no write or verification", async () => {
  const { client } = mount(host(), initialIntent);
  const input = await screen.findByLabelText("Dlubal API Key");
  fireEvent.change(input, { target: { value: "x".repeat(4097) } });
  await userEvent.click(screen.getByRole("button", { name: "保存并验证连接" }));
  expect(await screen.findByText(/凭据不符合插件 Schema/u)).toBeVisible();
  expect(input).toHaveValue("");
  expect(client.setSecret).not.toHaveBeenCalled();
  expect(client.verifyConnection).not.toHaveBeenCalled();
});
it("reads current ordinary authority after a conflict without claiming it saved", async () => {
  const client = host();
  client.setConfiguration.mockRejectedValueOnce({
    category: "revisionConflict",
  });
  client.getConfiguration
    .mockResolvedValueOnce(configuration)
    .mockResolvedValue({
      ...configuration,
      revision: 99,
      values: { units: "m" },
    });
  mount(client);
  await userEvent.click(
    await screen.findByRole("button", { name: "保存普通配置" }),
  );
  expect(await screen.findByText(/插件状态已变化/u)).toBeVisible();
  expect(screen.getByRole("combobox", { name: "单位" })).toHaveValue("m");
  expect(
    screen.queryByText("普通配置已保存，下一新任务生效。"),
  ).not.toBeInTheDocument();
});
it("keeps existing credentials after busy replacement and deletion; retries only on explicit action", async () => {
  const configured = {
    ...slot,
    configured: true,
    status: "storedUnverified" as const,
  };
  const client = host({ ...configuration, secretSlots: [configured] });
  client.deleteSecret.mockRejectedValueOnce({ category: "pluginBusy" });
  mount(client);
  await userEvent.click(
    await screen.findByRole("button", { name: "连接设置" }),
  );
  const input = screen.getByLabelText("Dlubal API Key");
  expect(input).toHaveValue("");
  expect(screen.getByText(/已配置；留空保留现有凭据/u)).toBeVisible();
  await userEvent.click(
    screen.getByRole("button", { name: "删除 Dlubal API Key" }),
  );
  expect(await screen.findByText(/现有任务仍在使用/u)).toBeVisible();
  expect(
    screen.getByRole("button", { name: "删除 Dlubal API Key" }),
  ).toBeEnabled();
  expect(client.deleteSecret).toHaveBeenCalledTimes(1);
  expect(client.verifyConnection).not.toHaveBeenCalled();
  await userEvent.click(
    screen.getByRole("button", { name: "删除 Dlubal API Key" }),
  );
  await waitFor(() =>
    expect(
      screen.queryByRole("button", { name: "删除 Dlubal API Key" }),
    ).not.toBeInTheDocument(),
  );
  expect(client.deleteSecret).toHaveBeenCalledTimes(2);
});
it.each([
  "authenticationFailed",
  "unsupportedSoftwareVersion",
  "authorizationRestricted",
  "quotaRestricted",
  "apiAccessRestricted",
  "connected",
] as const)(
  "reports the owner's %s state after explicit verification",
  async (state) => {
    const client = host({
      ...configuration,
      secretSlots: [{ ...slot, configured: true, status: "storedUnverified" }],
    });
    client.get.mockResolvedValue({
      ...plugin,
      revision: 9,
      connectionSettings: { ...plugin.connectionSettings, state },
    });
    client.verifyConnection.mockResolvedValue({
      ...plugin,
      revision: 9,
      connectionSettings: { ...plugin.connectionSettings, state },
    });
    mount(client);
    await userEvent.click(
      await screen.findByRole("button", { name: "连接设置" }),
    );
    await userEvent.click(screen.getByRole("button", { name: "验证连接" }));
    const labels = {
      authenticationFailed: "认证失败，请检查凭据",
      unsupportedSoftwareVersion: "软件构建不兼容",
      authorizationRestricted: "API 授权受限",
      quotaRestricted: "API 配额受限",
      apiAccessRestricted: "API 访问受限，原因尚不能进一步区分",
      connected: "已连接",
    };
    expect(await screen.findByText(labels[state])).toBeVisible();
    expect(client.setSecret).not.toHaveBeenCalled();
  },
);
it.each(["save", "verify"] as const)(
  "preserves the explicit diagnostic result after stable generic reads (%s)",
  async (action) => {
    const client = host({
      ...configuration,
      secretSlots: [{ ...slot, configured: true, status: "storedUnverified" }],
    });
    const stored: PluginViewV2 = {
      ...plugin,
      revision: 9,
      connectionSettings: {
        ...plugin.connectionSettings,
        state: "storedUnverified",
      },
    };
    client.get.mockResolvedValue(stored);
    client.setSecret.mockResolvedValue(stored);
    client.verifyConnection.mockResolvedValue({
      ...stored,
      connectionSettings: {
        ...stored.connectionSettings,
        state: "quotaRestricted",
      },
    });
    mount(client);
    await userEvent.click(
      await screen.findByRole("button", { name: "连接设置" }),
    );
    if (action === "save") {
      await userEvent.type(
        screen.getByLabelText("Dlubal API Key"),
        "fixture-only-key",
      );
    }
    await userEvent.click(
      screen.getByRole("button", {
        name: action === "save" ? "保存并验证连接" : "验证连接",
      }),
    );
    expect(
      await screen.findByText("本次连接验证结果：API 配额受限"),
    ).toBeVisible();
    expect(client.verifyConnection).toHaveBeenCalledTimes(1);
    expect(screen.queryByText(/^已连接$/u)).not.toBeInTheDocument();
  },
);
it("rejects a diagnostic response from a different store revision without replay", async () => {
  const client = host({
    ...configuration,
    secretSlots: [{ ...slot, configured: true, status: "storedUnverified" }],
  });
  client.get.mockResolvedValue({ ...plugin, revision: 9 });
  client.verifyConnection.mockResolvedValue({
    ...plugin,
    revision: 8,
    connectionSettings: { ...plugin.connectionSettings, state: "connected" },
  });
  mount(client);
  await userEvent.click(
    await screen.findByRole("button", { name: "连接设置" }),
  );
  await userEvent.click(screen.getByRole("button", { name: "验证连接" }));
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "验证连接" })).toBeEnabled(),
  );
  expect(client.verifyConnection).toHaveBeenCalledTimes(1);
  expect(screen.queryByText(/本次连接验证结果/u)).not.toBeInTheDocument();
  expect(screen.queryByText(/^已连接$/u)).not.toBeInTheDocument();
});
it("keeps an uncertain verification result unverified and clears temporary input", async () => {
  const client = host();
  client.verifyConnection.mockRejectedValueOnce({ category: "resultUnknown" });
  mount(client, initialIntent);
  const input = await screen.findByLabelText("Dlubal API Key");
  await userEvent.type(input, "new-key");
  await userEvent.click(screen.getByRole("button", { name: "保存并验证连接" }));
  expect(await screen.findByText(/操作结果尚未确认/u)).toBeVisible();
  expect(input).toHaveValue("");
  expect(screen.queryByText(/^已连接$/u)).not.toBeInTheDocument();
  expect(client.verifyConnection).toHaveBeenCalledTimes(1);
});
it.each(["retained", "noRequiredSlots"])(
  "does not open an initial key dialog for %s",
  async (reason) => {
    const client = host({
      ...configuration,
      secretSlots: reason === "retained" ? [{ ...slot, configured: true }] : [],
      configurationSchema:
        reason === "retained"
          ? configuration.configurationSchema
          : { type: "object", properties: {} },
    });
    const view = mount(client, initialIntent);
    await screen.findByRole("button", { name: "连接设置" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(view.consumed).not.toHaveBeenCalled();
  },
);
it("shows unsupported ordinary or mismatching secret schemas honestly and never offers JSON editing", async () => {
  mount(
    host({
      ...configuration,
      ordinarySchema: {
        type: "object",
        properties: { nested: { type: "object" } },
      },
      configurationSchema: { type: "object", properties: {} },
    }),
  );
  expect(await screen.findByText(/普通配置 Schema 暂不支持/u)).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "连接设置" }));
  expect(screen.getByText(/凭据 Schema 与安全 slot 不一致/u)).toBeVisible();
  expect(screen.getByRole("button", { name: "保存并验证连接" })).toBeDisabled();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
});
it.each([
  "javascript:alert(1)",
  "http://example.com/key",
  "https://user:pass@example.com/key",
])("does not activate an unsafe schema guide %s", async (url) => {
  const full = configuration.configurationSchema as {
    properties: Record<string, object>;
  };
  mount(
    host({
      ...configuration,
      configurationSchema: {
        ...full,
        properties: {
          ...full.properties,
          "api-key": {
            ...full.properties["api-key"],
            description: `[指南](${url})`,
          },
        },
      },
    }),
    initialIntent,
  );
  await screen.findByRole("dialog");
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});
it("clears every temporary secret after a partially successful multi-slot save", async () => {
  const second = { ...slot, fieldId: "second-key" };
  const full = configuration.configurationSchema as {
    properties: Record<string, object>;
  };
  const client = host({
    ...configuration,
    secretSlots: [slot, second],
    configurationSchema: {
      ...full,
      properties: {
        ...full.properties,
        "second-key": { ...full.properties["api-key"], title: "Second Key" },
      },
    },
  });
  const firstSave = client.setSecret.getMockImplementation()!;
  client.setSecret
    .mockImplementationOnce(firstSave)
    .mockRejectedValueOnce({ category: "secretStoreUnavailable" });
  mount(client, initialIntent);
  const first = await screen.findByLabelText("Dlubal API Key");
  const secondInput = screen.getByLabelText("Second Key");
  await userEvent.type(first, "first-temporary");
  await userEvent.type(secondInput, "second-temporary");
  await userEvent.click(screen.getByRole("button", { name: "保存并验证连接" }));
  expect(await screen.findByText(/凭据管理器当前不可用/u)).toBeVisible();
  expect(first).toHaveValue("");
  expect(secondInput).toHaveValue("");
  expect(client.verifyConnection).not.toHaveBeenCalled();
});
it("consumes the actual T25 explicit-install intent in the existing detail dialog", async () => {
  const client = host();
  const install = jest.fn().mockResolvedValue({
    schemaVersion: 3,
    operationId: "install-op",
    packageId: plugin.packageId,
    revision: 1,
    kind: "install",
    stage: "completed",
    state: "succeeded",
    startedAtMs: 1,
    updatedAtMs: 2,
    canCancel: false,
    cancelRequested: false,
  });
  client.get.mockResolvedValue({ ...plugin, operationId: "install-op" });
  function Harness() {
    const [installed, setInstalled] = useState(false);
    return (
      <PluginDetailDialog
        plugin={
          installed ? plugin : { ...plugin, installationState: "notInstalled" }
        }
        client={{ ...client, install } as unknown as PluginHostClient}
        nativeRuntime
        onRefresh={async () => {
          setInstalled(true);
        }}
        onClose={jest.fn()}
      />
    );
  }
  render(<Harness />);
  await userEvent.click(screen.getByRole("button", { name: "安装" }));
  expect(
    await screen.findByRole("dialog", { name: "配置 Dlubal RFEM" }),
  ).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "稍后设置" }));
  await waitFor(() =>
    expect(
      screen.queryByRole("dialog", { name: "配置 Dlubal RFEM" }),
    ).not.toBeInTheDocument(),
  );
  expect(
    screen.getByRole("dialog", { name: plugin.displayName }),
  ).toBeVisible();
  expect(screen.getByRole("switch", { name: "启用插件" })).toBeChecked();
  expect(screen.getByText("已安装")).toBeVisible();
});
it("does not render an ordinary field that conflicts with a declared secret slot", async () => {
  mount(
    host({
      ...configuration,
      ordinarySchema: {
        type: "object",
        properties: { "api-key": { type: "string" } },
        additionalProperties: false,
      },
      values: {},
    }),
  );
  expect(await screen.findByText(/普通配置 Schema 暂不支持/u)).toBeVisible();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
});
it("does not verify a saved secret after its panel was unmounted", async () => {
  let finish!: (view: PluginViewV2) => void;
  const client = host();
  client.setSecret.mockImplementationOnce(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  const view = mount(client, initialIntent);
  await userEvent.type(
    await screen.findByLabelText("Dlubal API Key"),
    "pending-key",
  );
  await userEvent.click(screen.getByRole("button", { name: "保存并验证连接" }));
  view.unmount();
  await act(async () => finish(plugin));
  expect(client.verifyConnection).not.toHaveBeenCalled();
});

it("clears temporary credentials and dialog when the Host client identity changes", async () => {
  const view = mount();
  await userEvent.click(
    await screen.findByRole("button", { name: "连接设置" }),
  );
  await userEvent.type(
    screen.getByLabelText("Dlubal API Key"),
    "old-client-key",
  );
  const replacement = host();
  view.rerender(
    <PluginConfigurationPanel
      {...view.props}
      client={replacement as unknown as PluginHostClient}
    />,
  );
  await waitFor(() => expect(replacement.getConfiguration).toHaveBeenCalled());
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "连接设置" }));
  expect(screen.getByLabelText("Dlubal API Key")).toHaveValue("");
  expect(replacement.setSecret).not.toHaveBeenCalled();
});

it("rereads external revision before saving and never upgrades a stale ordinary draft CAS", async () => {
  const client = host();
  const view = mount(client);
  expect(await screen.findByRole("combobox", { name: "单位" })).toHaveValue(
    "mm",
  );
  client.getConfiguration.mockResolvedValue({
    ...configuration,
    values: { units: "m" },
    revision: 41,
  });
  view.rerender(
    <PluginConfigurationPanel
      {...view.props}
      plugin={{ ...plugin, revision: 4 }}
    />,
  );
  await waitFor(() =>
    expect(screen.getByRole("combobox", { name: "单位" })).toHaveValue("m"),
  );
  await userEvent.click(screen.getByRole("button", { name: "保存普通配置" }));
  expect(client.setConfiguration).toHaveBeenCalledWith(
    expect.objectContaining({ expectedRevision: 4, values: { units: "m" } }),
  );
  expect(client.setConfiguration).not.toHaveBeenCalledWith(
    expect.objectContaining({ expectedRevision: 4, values: { units: "mm" } }),
  );
});

it("refreshes changed signed schema and clears transient secrets on an external revision", async () => {
  const client = host();
  const view = mount(client);
  await userEvent.click(
    await screen.findByRole("button", { name: "连接设置" }),
  );
  await userEvent.type(
    screen.getByLabelText("Dlubal API Key"),
    "old-schema-key",
  );
  client.getConfiguration.mockResolvedValue({
    ...configuration,
    ordinarySchema: {
      type: "object",
      properties: { precision: { type: "integer", title: "精度" } },
      additionalProperties: false,
    },
    values: { precision: 2 },
    revision: 41,
  });
  view.rerender(
    <PluginConfigurationPanel
      {...view.props}
      plugin={{ ...plugin, revision: 4 }}
    />,
  );
  expect(await screen.findByRole("spinbutton", { name: "精度" })).toHaveValue(
    2,
  );
  expect(
    screen.queryByRole("combobox", { name: "单位" }),
  ).not.toBeInTheDocument();
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "连接设置" }));
  expect(screen.getByLabelText("Dlubal API Key")).toHaveValue("");
});

it("ignores an old revision configuration read that arrives after the new revision", async () => {
  const client = host();
  let finish!: (value: PluginConfigurationV1) => void;
  client.getConfiguration.mockImplementationOnce(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  const view = mount(client);
  await waitFor(() => expect(client.getConfiguration).toHaveBeenCalledTimes(1));
  client.getConfiguration.mockResolvedValue({
    ...configuration,
    values: { units: "m" },
    revision: 41,
  });
  view.rerender(
    <PluginConfigurationPanel
      {...view.props}
      plugin={{ ...plugin, revision: 4 }}
    />,
  );
  await waitFor(() => expect(client.getConfiguration).toHaveBeenCalledTimes(2));
  expect(await screen.findByRole("combobox", { name: "单位" })).toHaveValue(
    "m",
  );
  await act(async () => finish(configuration));
  expect(screen.getByRole("combobox", { name: "单位" })).toHaveValue("m");
});

it("finishes one save-and-verify when its own Host revision arrives during the save", async () => {
  const client = host();
  const original = client.setSecret.getMockImplementation()!;
  let finish!: () => void;
  client.setSecret.mockImplementationOnce(async (request) => {
    const saved = await original(request);
    await new Promise<void>((resolve) => {
      finish = resolve;
    });
    return saved;
  });
  const view = mount(client, initialIntent);
  await userEvent.type(
    await screen.findByLabelText("Dlubal API Key"),
    "new-key",
  );
  await userEvent.click(screen.getByRole("button", { name: "保存并验证连接" }));
  await waitFor(() => expect(client.setSecret).toHaveBeenCalledTimes(1));
  view.rerender(
    <PluginConfigurationPanel
      {...view.props}
      plugin={{ ...plugin, revision: 4 }}
    />,
  );
  expect(screen.getByRole("dialog")).toBeVisible();
  await act(async () => finish());
  await waitFor(() => expect(client.verifyConnection).toHaveBeenCalledTimes(1));
  expect(client.verifyConnection).toHaveBeenCalledWith(
    expect.objectContaining({ expectedRevision: 4 }),
  );
});

it("does not verify when configuration read-back crosses an external Host revision", async () => {
  const client = host();
  mount(client, initialIntent);
  await userEvent.type(
    await screen.findByLabelText("Dlubal API Key"),
    "new-key",
  );
  client.get
    .mockResolvedValueOnce({ ...plugin, revision: 4 })
    .mockResolvedValueOnce({ ...plugin, revision: 5 });
  await userEvent.click(screen.getByRole("button", { name: "保存并验证连接" }));
  await waitFor(() => expect(client.get).toHaveBeenCalledTimes(4));
  expect(client.setSecret).toHaveBeenCalledTimes(1);
  expect(client.verifyConnection).not.toHaveBeenCalled();
  expect(screen.getByLabelText("Dlubal API Key")).toHaveValue("");
});

it("retains ordinary save feedback after its parent refresh publishes the saved Host revision", async () => {
  const client = host();
  function LiveView() {
    const [current, setCurrent] = useState(plugin);
    return (
      <PluginConfigurationPanel
        plugin={current}
        client={client as unknown as PluginHostClient}
        initialIntent={null}
        onInitialIntentConsumed={() => {}}
        onRefresh={async () => setCurrent(await client.get())}
      />
    );
  }
  render(<LiveView />);
  await userEvent.selectOptions(
    await screen.findByRole("combobox", { name: "单位" }),
    "m",
  );
  await userEvent.click(screen.getByRole("button", { name: "保存普通配置" }));
  expect(
    await screen.findByText("普通配置已保存，下一新任务生效。"),
  ).toBeVisible();
  expect(screen.getByRole("combobox", { name: "单位" })).toHaveValue("m");
  expect(client.setConfiguration).toHaveBeenCalledTimes(1);
});

it("retains the secret dialog and verified feedback after its parent refresh publishes the final Host revision", async () => {
  const client = host();
  function LiveView() {
    const [current, setCurrent] = useState(plugin);
    const [intent, setIntent] = useState<typeof initialIntent | null>(
      initialIntent,
    );
    return (
      <PluginConfigurationPanel
        plugin={current}
        client={client as unknown as PluginHostClient}
        initialIntent={intent}
        onInitialIntentConsumed={() => setIntent(null)}
        onRefresh={async () => setCurrent(await client.get())}
      />
    );
  }
  render(<LiveView />);
  await userEvent.type(
    await screen.findByLabelText("Dlubal API Key"),
    "new-key",
  );
  await userEvent.click(screen.getByRole("button", { name: "保存并验证连接" }));
  expect(
    await screen.findByText(
      "本次连接验证结果：软件或 API 服务暂不可用，请检查软件状态及网络连接",
    ),
  ).toBeVisible();
  expect(screen.getByRole("dialog")).toBeVisible();
  expect(screen.getByLabelText("Dlubal API Key")).toHaveValue("");
  expect(client.setSecret).toHaveBeenCalledTimes(1);
  expect(client.verifyConnection).toHaveBeenCalledTimes(1);
});

it("does not reset on a late acknowledged revision but resets a draft on a newer external revision", async () => {
  const client = host();
  const view = mount(client);
  await userEvent.selectOptions(
    await screen.findByRole("combobox", { name: "单位" }),
    "m",
  );
  await userEvent.click(screen.getByRole("button", { name: "保存普通配置" }));
  await screen.findByText("普通配置已保存，下一新任务生效。");
  view.rerender(
    <PluginConfigurationPanel
      {...view.props}
      plugin={{ ...plugin, revision: 4 }}
    />,
  );
  expect(screen.getByText("普通配置已保存，下一新任务生效。")).toBeVisible();
  await userEvent.selectOptions(
    screen.getByRole("combobox", { name: "单位" }),
    "mm",
  );
  view.rerender(
    <PluginConfigurationPanel
      {...view.props}
      plugin={{ ...plugin, revision: 5 }}
    />,
  );
  await waitFor(() =>
    expect(screen.getByRole("combobox", { name: "单位" })).toHaveValue("m"),
  );
  expect(
    screen.queryByText("普通配置已保存，下一新任务生效。"),
  ).not.toBeInTheDocument();
  expect(client.setConfiguration).toHaveBeenCalledTimes(1);
});
