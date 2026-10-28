import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginConfigurationPanel } from "@/components/plugins/plugins/plugin-configuration-panel";
import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import type { PluginHostClient } from "@/lib/plugins/client";
import { PluginDetailPage } from "@/components/plugins/plugins/plugin-detail-page";
jest.mock("@/components/plugins/plugins/plugin-skills-panel", () => ({
  PluginSkillsPanel: () => null,
}));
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

it("places the connection verification action in the connector menu on the detail page", async () => {
  if (!window.PointerEvent)
    Object.defineProperty(window, "PointerEvent", {
      configurable: true,
      value: MouseEvent,
    });
  const configuredSlot = {
    ...slot,
    configured: true,
    revision: 1,
    status: "storedUnverified" as const,
  };
  const client = {
    ...host({ ...configuration, secretSlots: [configuredSlot] }),
    listSkills: jest.fn(async () => ({
      schemaVersion: 1,
      packageId: plugin.packageId,
      revision: plugin.revision,
      skills: [],
    })),
  };
  render(
    <PluginDetail
      plugin={plugin}
      client={client as unknown as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  await screen.findByRole("button", { name: /更换/ });
  expect(
    screen.queryByRole("button", { name: "验证连接" }),
  ).not.toBeInTheDocument();
  await userEvent.click(
    await screen.findByRole("button", { name: "连接器操作" }),
  );
  await userEvent.click(
    await screen.findByRole("menuitem", { name: "验证连接" }),
  );
  await waitFor(() => expect(client.verifyConnection).toHaveBeenCalledTimes(1));
});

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
      await screen.findByRole("button", { name: /^(设置|更换) /u }),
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

it("keeps connection settings without exposing runtime configuration editing", async () => {
  const { client } = mount(host({ ...configuration, pendingApply: true }));
  expect(
    await screen.findByRole("button", { name: /^(设置|更换) /u }),
  ).toBeEnabled();
  expect(
    screen.queryByRole("heading", { name: "配置" }),
  ).not.toBeInTheDocument();
  expect(screen.queryByLabelText("单位")).not.toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "保存普通配置" }),
  ).not.toBeInTheDocument();
  expect(
    screen.queryByText(/普通配置|等待现有任务结束后应用/u),
  ).not.toBeInTheDocument();
  expect(client.setConfiguration).not.toHaveBeenCalled();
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
it("saves an RFEM key without connecting while the plugin is disabled", async () => {
  let view: PluginViewV2 = {
    ...plugin,
    packageId: "dlubal-rfem",
    enabled: false,
  };
  let config: PluginConfigurationV1 = {
    ...configuration,
    packageId: "dlubal-rfem",
  };
  const reconnect = jest.fn();
  const client = {
    get: jest.fn(async () => view),
    getConfiguration: jest.fn(async () => config),
    reconnect,
    setSecret: jest.fn(async () => {
      const savedSlot = {
        ...slot,
        configured: true,
        revision: 1,
        status: "storedUnverified" as const,
      };
      config = { ...config, secretSlots: [savedSlot] };
      view = {
        ...view,
        revision: 4,
        connectionSettings: {
          state: "storedUnverified",
          secretSlots: [savedSlot],
        },
      };
      return view;
    }),
  };
  render(
    <PluginConfigurationPanel
      plugin={view}
      client={client as unknown as PluginHostClient}
      initialIntent={null}
      onInitialIntentConsumed={jest.fn()}
    />,
  );
  await userEvent.click(
    await screen.findByRole("button", { name: "设置 Dlubal API Key" }),
  );
  await userEvent.type(screen.getByLabelText("Dlubal API Key"), "fixture-key");
  await userEvent.click(screen.getByRole("button", { name: "保存凭据" }));
  await waitFor(() => expect(client.setSecret).toHaveBeenCalledTimes(1));
  expect(reconnect).not.toHaveBeenCalled();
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
    await screen.findByRole("button", { name: /^(设置|更换) /u }),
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
      await screen.findByRole("button", { name: /^(设置|更换) /u }),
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
      await screen.findByRole("button", { name: /^(设置|更换) /u }),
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
    await screen.findByRole("button", { name: /^(设置|更换) /u }),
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
    if (reason === "retained") {
      await screen.findByRole("button", { name: /^(设置|更换) /u });
    } else {
      await waitFor(() => expect(client.getConfiguration).toHaveBeenCalled());
      expect(
        screen.queryByRole("button", { name: /^(设置|更换) /u }),
      ).not.toBeInTheDocument();
    }
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(view.consumed).not.toHaveBeenCalled();
  },
);
it("shows mismatching secret schemas honestly and never offers JSON editing", async () => {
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
  await userEvent.click(
    await screen.findByRole("button", { name: /^(设置|更换) /u }),
  );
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
      <PluginDetailPage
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
    screen.getByRole("heading", { name: plugin.displayName }),
  ).toBeVisible();
  expect(screen.getByRole("switch", { name: "启用插件" })).toBeChecked();
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  expect(await screen.findByRole("menuitem", { name: "更新" })).toBeVisible();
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
    await screen.findByRole("button", { name: /^(设置|更换) /u }),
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
  await userEvent.click(screen.getByRole("button", { name: /^(设置|更换) /u }));
  expect(screen.getByLabelText("Dlubal API Key")).toHaveValue("");
  expect(replacement.setSecret).not.toHaveBeenCalled();
});

it("refreshes changed signed schema and clears transient secrets on an external revision", async () => {
  const client = host();
  const view = mount(client);
  await userEvent.click(
    await screen.findByRole("button", { name: /^(设置|更换) /u }),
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
  await waitFor(() => expect(client.getConfiguration).toHaveBeenCalledTimes(2));
  expect(screen.queryByLabelText("精度")).not.toBeInTheDocument();
  expect(
    screen.queryByRole("combobox", { name: "单位" }),
  ).not.toBeInTheDocument();
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /^(设置|更换) /u }));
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
    configurationSchema: {
      type: "object",
      properties: {
        "api-key": {
          type: "string",
          title: "新版 API Key",
          format: "password",
          writeOnly: true,
        },
      },
    },
    revision: 41,
  });
  view.rerender(
    <PluginConfigurationPanel
      {...view.props}
      plugin={{ ...plugin, revision: 4 }}
    />,
  );
  await waitFor(() => expect(client.getConfiguration).toHaveBeenCalledTimes(2));
  await userEvent.click(
    await screen.findByRole("button", { name: /^(设置|更换) /u }),
  );
  expect(screen.getByLabelText("新版 API Key")).toBeVisible();
  await act(async () => finish(configuration));
  expect(screen.getByLabelText("新版 API Key")).toBeVisible();
  expect(screen.queryByLabelText("Dlubal API Key")).not.toBeInTheDocument();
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

it("offers explicit verification of saved credentials without reopening or resaving them", async () => {
  const configured = {
    ...slot,
    configured: true,
    status: "storedUnverified" as const,
  };
  const client = host({ ...configuration, secretSlots: [configured] });
  mount(client);
  expect(
    await screen.findByRole("button", { name: "更换 Dlubal API Key" }),
  ).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "验证连接" }));
  await waitFor(() =>
    expect(client.verifyConnection).toHaveBeenCalledWith({
      packageId: plugin.packageId,
      expectedRevision: plugin.revision,
      requestId: expect.any(String),
    }),
  );
  expect(await screen.findByText(/本次连接验证结果/u)).toBeVisible();
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(client.setSecret).not.toHaveBeenCalled();
});
