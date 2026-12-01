import { toast } from "@/components/ui/toast";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginDetail } from "@/features/plugins/components/plugins/plugin-detail";
import { PluginDetailPage } from "@/features/plugins/components/plugins/plugin-detail-page";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
jest.mock("@/features/plugins/components/plugins/plugin-skills-panel", () => ({
  PluginSkillsPanel: () => null,
}));
import { createPluginAgentClient } from "@/features/plugins/agent-client";
import type { PluginClient } from "@/features/plugins/client";
import type {
  PluginViewV3,
  PluginOperationV3,
} from "@/features/plugins/view-types";
jest.mock("@/features/plugins/agent-client", () => ({
  ...jest.requireActual("@/features/plugins/agent-client"),
  createPluginAgentClient: jest.fn(),
}));
const connection = {
  assistantId: "agent" as const,
  agentServerUrl: "http://127.0.0.1:2024",
  uiAccessToken: "test-access",
};
const threadId = "00000000-0000-0000-0000-000000000001";
const runtimeTools = {
  schemaVersion: 2,
  identity: {
    packageId: "third-package",
    sourceIdentity: "github:XIAOYUGAN666/opendesign-plugins",
  },
  revision: 1,
  toolCatalogDigest: "digest",
  tools: [],
  activeThreadIds: [threadId],
};
beforeAll(() => {
  if (!window.PointerEvent)
    Object.defineProperty(window, "PointerEvent", {
      configurable: true,
      value: MouseEvent,
    });
});
function fixtureClient(overrides: Partial<PluginClient> = {}): PluginClient {
  return {
    setupResult: () => undefined,
    versions: () => [],
    serverSettings: async () => [],
    previewUninstall: async () => ({ previewId: "fixture", components: [] }),
    getConfiguration: jest.fn(async () => {
      throw new Error("unconfigured fixture");
    }),
    ...overrides,
  } as PluginClient;
}
const installOperation: PluginOperationV3 = {
  schemaVersion: 3,
  operationId: "install-op",
  packageId: "third-package",
  kind: "install",
  state: "succeeded",
  stage: "completed",
  revision: 2,
  startedAtMs: 1,
  updatedAtMs: 2,
  canCancel: false,
  cancelRequested: false,
};
const missingSecretPlugin = { ...pluginWithSecret() };
function pluginWithSecret(): PluginViewV3 {
  return {
    schemaVersion: 3,
    packageId: "third-package",
    displayName: "Third package",
    enabled: true,
    engineeringReady: false,
    mcpReady: true,
    installationState: "installed",
    operationId: "install-op",
    revision: 5,
    presentation: {
      name: "Third package",
      category: "Engineering Design",
      iconKey: "generic",
    },
    secretSlots: [
      {
        componentId: "connector",
        fieldId: "api_key",
        requiredForEngineering: true,
        configured: false,
        revision: 0,
      },
    ],
    softwareConnection: {
      state: "disconnected",
      reason: "credentialMissing",
      retryDisposition: "userAction",
    },
  };
}
const plugin: PluginViewV3 = {
  schemaVersion: 3,
  packageId: "third-package",
  displayName: "Third package",
  description: "Engineering tools",
  enabled: false,
  engineeringReady: false,
  mcpReady: false,
  installationState: "notInstalled",
  revision: 3,
  presentation: {
    name: "Third package",
    category: "engineering",
    iconKey: "generic",
  },
  secretSlots: [],
  softwareConnection: {
    state: "disconnected",
    reason: "none",
    retryDisposition: "none",
  },
};
it("shows six information rows in order and opens declared links", async () => {
  const openLink = jest.fn().mockResolvedValue(undefined);
  render(
    <PluginDetail
      plugin={{
        ...plugin,
        presentation: {
          ...plugin.presentation,
          author: "OpenDesign team",
          version: "1.0.0",
          interface: {
            presentationDigest: "sha256:fixture",
            longDescription: "- 创建模型\n- 查看结果",
            capabilities: ["Structural modeling", "Results"],
            links: {
              websiteURL: "https://example.com",
              supportURL: "https://example.com/support",
            },
            assets: {},
          },
        },
      }}
      client={fixtureClient({ openLink })}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  const overview = screen.getByRole("region", { name: "概览" });
  expect(
    within(overview)
      .getAllByRole("listitem")
      .map((item) => item.textContent),
  ).toEqual(["创建模型", "查看结果"]);
  expect(
    within(overview).queryByRole("button", { name: "网站" }),
  ).not.toBeInTheDocument();
  const info = screen.getByRole("region", { name: "信息" });
  expect(
    within(info)
      .getAllByRole("term")
      .map((term) => term.textContent),
  ).toEqual(["功能", "开发者", "类别", "版本", "网站", "支持"]);
  expect(within(info).getByText("Structural modeling, Results")).toBeVisible();
  expect(within(info).getByText("OpenDesign team")).toBeVisible();
  await userEvent.click(within(info).getByRole("button", { name: "网站" }));
  expect(openLink).toHaveBeenCalledWith({
    packageId: "third-package",
    presentationDigest: "sha256:fixture",
    linkRole: "websiteURL",
  });
  expect(within(info).getByRole("button", { name: "支持" })).toBeVisible();
});
it("groups connector tools and preserves their preferences when the server is off", async () => {
  let enabled = true;
  let discovering = false;
  let finishSave: (() => void) | undefined;
  const saveServerSetting = jest.fn(async (_id, target, value) => {
    if (target[0] === "tool") {
      await new Promise<void>((resolve) => {
        finishSave = resolve;
      });
    } else {
      enabled = value;
      discovering = true;
    }
  });
  render(
    <PluginDetail
      plugin={{ ...plugin, installationState: "installed", enabled: true }}
      client={fixtureClient({
        saveServerSetting,
        serverSettings: async () => [
          {
            id: "server",
            displayName: "Connector",
            enabled,
            approval: "auto",
            toolApprovals: { inspect: "prompt" },
            oauth: false,
            authorization: null,
            toolsDiscovered: !discovering,
            tools: discovering
              ? []
              : [
                  {
                    id: "inspect",
                    description: "",
                    readOnly: true,
                    enabled: true,
                  },
                  {
                    id: "modify",
                    description: "",
                    readOnly: false,
                    enabled: false,
                  },
                ],
          },
        ],
      })}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  const connector = await screen.findByRole("region", { name: "连接器" });
  const user = userEvent.setup();
  const reads = within(connector).getByRole("button", { name: /只读工具/ });
  const writes = within(connector).getByRole("button", { name: /写入工具/ });
  expect(reads).toHaveAttribute("aria-expanded", "false");
  await user.click(reads);
  expect(writes).toHaveAttribute("aria-expanded", "false");
  await user.click(writes);
  const read = within(connector).getByRole("group", { name: "只读工具" });
  const write = within(connector).getByRole("group", { name: "写入工具" });
  const inspect = within(read).getByRole("switch", { name: "启用 inspect" });
  const modify = within(write).getByRole("switch", { name: "启用 modify" });
  await user.click(inspect);
  expect(inspect).toHaveAttribute("aria-disabled", "true");
  expect(modify).not.toHaveAttribute("aria-disabled", "true");
  expect(
    within(connector).getByRole("switch", { name: "启用 server" }),
  ).not.toHaveAttribute("aria-disabled", "true");
  await act(async () => finishSave?.());
  expect(reads).toHaveAttribute("aria-expanded", "true");
  expect(writes).toHaveAttribute("aria-expanded", "true");
  saveServerSetting.mockClear();
  await user.click(
    within(connector).getByRole("switch", { name: "启用 server" }),
  );
  await waitFor(() => {
    expect(inspect).toHaveAttribute("aria-disabled", "true");
    expect(modify).toHaveAttribute("aria-disabled", "true");
    expect(within(read).getByRole("combobox")).toBeDisabled();
  });
  expect(inspect).toBeChecked();
  expect(modify).not.toBeChecked();
  expect(within(read).getByRole("combobox")).toHaveTextContent("每次询问");
  expect(saveServerSetting).toHaveBeenCalledTimes(1);
  expect(saveServerSetting).toHaveBeenCalledWith(
    "third-package",
    ["server", "third-package@official", "server"],
    false,
  );
  const serverSwitch = within(connector).getByRole("switch", {
    name: "启用 server",
  });
  await waitFor(() =>
    expect(serverSwitch).not.toHaveAttribute("aria-disabled", "true"),
  );
  await user.click(serverSwitch);
  await waitFor(() =>
    expect(inspect).not.toHaveAttribute("aria-disabled", "true"),
  );
  expect(within(connector).getByRole("button", { name: /只读工具/ })).toBe(
    reads,
  );
  expect(reads).toHaveAttribute("aria-expanded", "true");
  expect(writes).toHaveAttribute("aria-expanded", "true");
});
it("sets approval for all tools and shows mixed after an individual change", async () => {
  let approval: "auto" | "writes" = "auto";
  let overrides: Record<string, "prompt"> = {};
  const saveServerSetting = jest.fn(async (_id, target, value) => {
    if (target[0] === "tool") {
      overrides = { [target[3]]: value };
    } else {
      approval = value;
      overrides = {};
    }
  });
  render(
    <PluginDetail
      plugin={{ ...plugin, installationState: "installed", enabled: true }}
      client={fixtureClient({
        saveServerSetting,
        serverSettings: async () => [
          {
            id: "server",
            displayName: "Connector",
            enabled: true,
            approval,
            toolApprovals: overrides,
            oauth: false,
            authorization: null,
            toolsDiscovered: true,
            tools: [
              { id: "inspect", readOnly: true, description: "", enabled: true },
              {
                id: "modify",
                readOnly: false,
                description: "",
                enabled: false,
              },
            ],
          },
        ],
      })}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  const user = userEvent.setup();
  const connector = await screen.findByRole("combobox", {
    name: "server 审批",
  });
  expect(screen.queryByText("默认审批")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: /只读工具/ }));
  await user.click(screen.getByRole("button", { name: /写入工具/ }));
  const inspect = screen.getByRole("combobox", { name: "inspect 审批" });
  const modify = screen.getByRole("combobox", { name: "modify 审批" });
  expect(inspect).toHaveTextContent("自动");
  await user.click(inspect);
  const toolMenu = await screen.findByRole("listbox");
  expect(
    within(toolMenu)
      .getAllByRole("option")
      .map((item) => item.textContent),
  ).toEqual(["自动", "每次询问"]);
  await user.click(within(toolMenu).getByRole("option", { name: "每次询问" }));
  await waitFor(() => expect(connector).toHaveTextContent("混合"));
  expect(inspect).toHaveTextContent("每次询问");
  expect(modify).toHaveTextContent("自动");

  await user.click(connector);
  const list = await screen.findByRole("listbox");
  const mixed = within(list).getAllByRole("option")[0];
  expect(mixed).toHaveTextContent("混合");
  expect(mixed).toHaveAttribute("aria-disabled", "true");
  expect(mixed.nextElementSibling).toHaveAttribute(
    "data-slot",
    "select-separator",
  );
  expect(within(list).getByText("根据当前权限模式处理")).toBeVisible();
  expect(within(list).getByText("每次调用工具前询问")).toBeVisible();
  expect(within(list).getByText("跳过只读操作，写入操作前询问")).toBeVisible();
  await user.click(within(list).getByRole("option", { name: /写入询问/ }));
  expect(saveServerSetting).toHaveBeenCalledTimes(2);
  expect(saveServerSetting).toHaveBeenLastCalledWith(
    "third-package",
    ["server", "third-package@official", "server", "approval"],
    "writes",
  );
  await waitFor(() => expect(connector).toHaveTextContent("写入询问"));
  expect(inspect).toHaveTextContent("自动");
  expect(modify).toHaveTextContent("每次询问");
  await user.click(modify);
  expect(
    (await screen.findAllByRole("option")).map((item) => item.textContent),
  ).toEqual(["自动", "每次询问"]);
  expect(screen.getByRole("switch", { name: "启用 inspect" })).toBeChecked();
  expect(screen.getByRole("switch", { name: "启用 modify" })).not.toBeChecked();
});

it("disables connector settings while showing the saved server choice", async () => {
  const saveServerSetting = jest.fn();
  const client = fixtureClient({
    saveServerSetting,
    serverSettings: async () => [
      {
        id: "server",
        displayName: "Connector",
        enabled: true,
        approval: "auto",
        toolApprovals: {},
        oauth: true,
        authorization: null,
        toolsDiscovered: false,
        tools: [],
      },
    ],
  });
  const detail = (enabled: boolean) => (
    <PluginDetail
      plugin={{ ...plugin, installationState: "installed", enabled }}
      client={client}
      nativeRuntime
      onRefresh={jest.fn()}
    />
  );
  const view = render(detail(false));
  const toggle = await screen.findByRole("switch", { name: "启用 server" });
  expect(toggle).toBeChecked();
  expect(toggle).toHaveAttribute("aria-disabled", "true");
  expect(screen.getByRole("combobox", { name: "server 审批" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "授权" })).toBeDisabled();
  await userEvent.click(toggle);
  expect(saveServerSetting).not.toHaveBeenCalled();
  view.rerender(detail(true));
  expect(toggle).toBeChecked();
  expect(toggle).not.toHaveAttribute("aria-disabled", "true");
});
it("confirms the exact selected version before submitting a replacement", async () => {
  const startVersion = jest.fn().mockResolvedValue({
    ...installOperation,
    kind: "update",
  });
  const close = jest.fn();
  const user = userEvent.setup();
  render(
    <PluginDetail
      plugin={{
        ...plugin,
        installationState: "installed",
        pluginVersion: "1.0.1",
      }}
      client={fixtureClient({
        startVersion,
        versions: () => ["1.0.2", "1.0.1", "1.0.0"],
      })}
      nativeRuntime
      onRefresh={jest.fn()}
      onOperationStarted={close}
    />,
  );
  await user.click(screen.getByRole("button", { name: "插件操作" }));
  await user.click(
    await screen.findByRole("menuitem", { name: "安装其他版本" }),
  );
  const dialog = await screen.findByRole("dialog", { name: "安装其他版本" });
  expect(within(dialog).getByText("当前版本 1.0.1")).toBeVisible();
  expect(within(dialog).getByRole("button", { name: "安装" })).toBeDisabled();
  await user.click(within(dialog).getByRole("combobox", { name: "选择版本" }));
  expect(
    await screen.findByRole("option", { name: /1.0.1.*当前/ }),
  ).toHaveAttribute("aria-disabled", "true");
  await user.click(screen.getByRole("option", { name: "1.0.0" }));
  expect(startVersion).not.toHaveBeenCalled();
  await user.click(within(dialog).getByRole("button", { name: "安装 1.0.0" }));
  await waitFor(() =>
    expect(startVersion).toHaveBeenCalledWith("third-package", "1.0.0"),
  );
  expect(startVersion).toHaveBeenCalledTimes(1);
  expect(close).toHaveBeenCalled();
});
it("locks the menu for the lifetime of the update status without locking the plugin switch", async () => {
  const setEnabled = jest.fn().mockResolvedValue(undefined);
  const client = fixtureClient({ setEnabled });
  const status: PluginOperationV3 = {
    ...installOperation,
    kind: "update",
    state: "running",
    stage: "downloading",
    targetVersion: "1.0.0",
  };
  const detail = (operation: PluginOperationV3) => (
    <PluginDetail
      plugin={{ ...plugin, installationState: "installed", enabled: true }}
      client={client}
      nativeRuntime
      onRefresh={jest.fn()}
      operation={operation}
    />
  );
  const view = render(detail(status));
  const menu = screen.getByRole("button", { name: "插件操作" });
  const toggle = screen.getByRole("switch", { name: "启用插件" });
  expect(menu).toBeDisabled();
  await userEvent.click(toggle);
  expect(setEnabled).toHaveBeenCalledWith(
    expect.objectContaining({ enabled: false }),
  );
  view.rerender(detail({ ...status, state: "cancelled" }));
  expect(menu).toBeDisabled();
  expect(toggle).not.toHaveAttribute("aria-disabled", "true");
  view.rerender(detail({ ...status, state: "failed" }));
  expect(menu).toBeDisabled();
  expect(screen.getByRole("region", { name: "插件安装状态" })).toBeVisible();
  view.rerender(detail({ ...status, state: "cancelled", discarded: true }));
  expect(menu).toBeEnabled();
  expect(
    screen.queryByRole("region", { name: "插件安装状态" }),
  ).not.toBeInTheDocument();
});
it("keeps a failed removal separate from activation and new mutation intents", async () => {
  const retry = jest.fn(async () => undefined);
  render(
    <PluginDetail
      plugin={{
        ...plugin,
        enabled: true,
        installationState: "activationPending",
        operationId: "removal",
      }}
      operation={{
        ...installOperation,
        operationId: "removal",
        kind: "uninstall",
        state: "failed",
        stage: "removing",
        error: "pluginBusy",
      }}
      client={fixtureClient({})}
      nativeRuntime
      onRefresh={jest.fn()}
      onRetryUninstall={retry}
    />,
  );
  expect(screen.getByRole("button", { name: "重试本次卸载" })).toBeEnabled();
  expect(screen.getByRole("button", { name: "插件操作" })).toBeDisabled();
  expect(
    screen.queryByRole("button", { name: "重试激活" }),
  ).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "重试本次卸载" }));
  expect(retry).toHaveBeenCalledWith("removal");
});
it("does not replay stored package errors as a permanent status section", () => {
  render(
    <PluginDetail
      plugin={{ ...plugin, error: "tampered" }}
      client={fixtureClient({})}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  expect(
    screen.queryByRole("region", { name: "插件状态" }),
  ).not.toBeInTheDocument();
});
it("test_explicit_install_missing_secret_requests_configuration_once", async () => {
  const prompt = jest.fn();
  const client = {
    setupResult: () => undefined,
    versions: () => [],
    serverSettings: async () => [],
    previewUninstall: async () => ({ previewId: "test", components: [] }),
    install: jest.fn().mockResolvedValue(installOperation),
    get: jest.fn().mockResolvedValue(missingSecretPlugin),
  } as unknown as PluginClient;
  const props = {
    plugin,
    client,
    nativeRuntime: true,
    onRefresh: jest.fn(),
    onInitialConfigurationIntent: prompt,
  };
  const { rerender } = render(<PluginDetail {...props} />);
  await userEvent.click(screen.getByRole("button", { name: "安装" }));
  await waitFor(() => expect(prompt).toHaveBeenCalledTimes(1));
  expect(prompt).toHaveBeenCalledWith({
    packageId: plugin.packageId,
    installOperationId: "install-op",
    requestId: expect.any(String),
  });
  rerender(
    <PluginDetail
      {...props}
      operation={{ ...installOperation, revision: 3 }}
    />,
  );
  expect(prompt).toHaveBeenCalledTimes(1);
  await userEvent.click(screen.getByRole("button", { name: "安装" }));
  await waitFor(() => expect(client.install).toHaveBeenCalledTimes(2));
  expect(prompt).toHaveBeenCalledTimes(1);
});
it.each(["rehydrate", "update", "reconnect"])(
  "test_navigation_rehydrate_update_and_reconnect_never_prompt: %s",
  (reason) => {
    const prompt = jest.fn();
    render(
      <PluginDetail
        plugin={missingSecretPlugin}
        client={fixtureClient({})}
        nativeRuntime
        onRefresh={jest.fn()}
        operation={{
          ...installOperation,
          kind: reason === "update" ? "update" : "install",
        }}
        onInitialConfigurationIntent={prompt}
      />,
    );
    expect(prompt).not.toHaveBeenCalled();
  },
);
it.each([true, false])(
  "test_retained_secret_reinstall_and_rhino_do_not_prompt: configured %s",
  async (configured) => {
    const prompt = jest.fn();
    const view = {
      ...missingSecretPlugin,
      secretSlots: configured
        ? missingSecretPlugin.secretSlots.map((slot) => ({
            ...slot,
            configured: true,
          }))
        : [],
    };
    const client = {
      setupResult: () => undefined,
      versions: () => [],
      serverSettings: async () => [],
      previewUninstall: async () => ({ previewId: "test", components: [] }),
      install: jest.fn().mockResolvedValue(installOperation),
      get: jest.fn().mockResolvedValue(view),
    } as unknown as PluginClient;
    render(
      <PluginDetail
        plugin={plugin}
        client={client}
        nativeRuntime
        onRefresh={jest.fn()}
        onInitialConfigurationIntent={prompt}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "安装" }));
    await waitFor(() => expect(client.get).toHaveBeenCalled());
    expect(prompt).not.toHaveBeenCalled();
  },
);
it("requests configuration only after the locally accepted queued installation succeeds", async () => {
  const prompt = jest.fn();
  const client = {
    setupResult: () => undefined,
    versions: () => [],
    serverSettings: async () => [],
    previewUninstall: async () => ({ previewId: "test", components: [] }),
    install: jest
      .fn()
      .mockResolvedValue({ ...installOperation, state: "queued" }),
    get: jest.fn().mockResolvedValue(missingSecretPlugin),
  } as unknown as PluginClient;
  const props = {
    plugin,
    client,
    nativeRuntime: true,
    onRefresh: jest.fn(),
    onInitialConfigurationIntent: prompt,
  };
  const view = render(<PluginDetail {...props} />);
  await userEvent.click(screen.getByRole("button", { name: "安装" }));
  expect(prompt).not.toHaveBeenCalled();
  view.rerender(
    <PluginDetail
      {...props}
      plugin={missingSecretPlugin}
      operation={installOperation}
    />,
  );
  await waitFor(() => expect(prompt).toHaveBeenCalledTimes(1));
});
it.each(["navigation", "notInteractive", "unmount"])(
  "discards an unfinished install prompt after %s",
  async (reason) => {
    let finish!: (operation: PluginOperationV3) => void;
    const prompt = jest.fn();
    const client = {
      setupResult: () => undefined,
      versions: () => [],
      serverSettings: async () => [],
      previewUninstall: async () => ({ previewId: "test", components: [] }),
      install: jest.fn().mockImplementation(
        () =>
          new Promise((resolve) => {
            finish = resolve;
          }),
      ),
      get: jest.fn().mockResolvedValue(missingSecretPlugin),
    } as unknown as PluginClient;
    const props = {
      plugin,
      client,
      nativeRuntime: true,
      onRefresh: jest.fn(),
      onInitialConfigurationIntent: prompt,
    };
    const view = render(<PluginDetail {...props} />);
    await userEvent.click(screen.getByRole("button", { name: "安装" }));
    if (reason === "unmount") view.unmount();
    else
      view.rerender(
        <PluginDetail
          {...props}
          plugin={
            reason === "navigation"
              ? { ...plugin, packageId: "replacement" }
              : plugin
          }
          interactive={reason !== "notInteractive"}
        />,
      );
    await act(async () => finish(installOperation));
    if (reason === "notInteractive") view.rerender(<PluginDetail {...props} />);
    expect(prompt).not.toHaveBeenCalled();
  },
);
it("does not open configuration after a sibling dialog obscures the detail page", async () => {
  let finish!: (value: PluginOperationV3) => void;
  const client = {
    setupResult: () => undefined,
    versions: () => [],
    serverSettings: async () => [],
    previewUninstall: async () => ({ previewId: "test", components: [] }),
    install: jest.fn().mockImplementation(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    ),
    get: jest.fn().mockResolvedValue(missingSecretPlugin),
  } as unknown as PluginClient;
  const viewOf = (open: boolean) => (
    <>
      <PluginDetailPage
        plugin={plugin}
        client={client}
        nativeRuntime
        onRefresh={jest.fn()}
        onClose={jest.fn()}
      />
      <Dialog open={open}>
        <DialogContent>
          <DialogTitle>其他弹窗</DialogTitle>
        </DialogContent>
      </Dialog>
    </>
  );
  const view = render(viewOf(false));
  const detail = screen.getByRole("complementary", { name: "插件详情" });
  await userEvent.click(screen.getByRole("button", { name: "安装" }));
  const priorReads = jest.mocked(client.get).mock.calls.length;
  view.rerender(viewOf(true));
  await screen.findByRole("dialog", { name: "其他弹窗" });
  await waitFor(() =>
    expect(detail.closest('[aria-hidden="true"], [inert]')).not.toBeNull(),
  );
  await act(async () => finish(installOperation));
  view.rerender(viewOf(false));
  expect(client.get).toHaveBeenCalledTimes(priorReads);
});

it.each(["failed", "cancelled"] as const)(
  "never prompts after a %s install",
  async (state) => {
    const prompt = jest.fn();
    const client = {
      setupResult: () => undefined,
      versions: () => [],
      serverSettings: async () => [],
      previewUninstall: async () => ({ previewId: "test", components: [] }),
      install: jest.fn().mockResolvedValue({ ...installOperation, state }),
      get: jest.fn(),
    } as unknown as PluginClient;
    render(
      <PluginDetail
        plugin={plugin}
        client={client}
        nativeRuntime
        onRefresh={jest.fn()}
        onInitialConfigurationIntent={prompt}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "安装" }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "安装" })).toBeEnabled(),
    );
    expect(client.get).not.toHaveBeenCalled();
    expect(prompt).not.toHaveBeenCalled();
  },
);
it.each(["package", "operation", "repair"])(
  "rejects a mismatching %s installation readback",
  async (mismatch) => {
    const prompt = jest.fn();
    const view = {
      ...missingSecretPlugin,
      ...(mismatch === "package"
        ? { packageId: "another-package" }
        : mismatch === "operation"
          ? { operationId: "another-op" }
          : { installationState: "repairRequired" as const }),
    };
    const client = {
      setupResult: () => undefined,
      versions: () => [],
      serverSettings: async () => [],
      previewUninstall: async () => ({ previewId: "test", components: [] }),
      install: jest.fn().mockResolvedValue(installOperation),
      get: jest.fn().mockResolvedValue(view),
    } as unknown as PluginClient;
    render(
      <PluginDetail
        plugin={plugin}
        client={client}
        nativeRuntime
        onRefresh={jest.fn()}
        onInitialConfigurationIntent={prompt}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "安装" }));
    await waitFor(() => expect(client.get).toHaveBeenCalled());
    expect(prompt).not.toHaveBeenCalled();
  },
);
it("does not repeat an unknown mutation", async () => {
  const notify = jest
    .spyOn(toast, "add")
    .mockImplementation(() => "test-toast");
  const update = jest.fn().mockRejectedValue({
    category: "resultUnknown",
    message: "secret should never show",
  });
  render(
    <PluginDetail
      plugin={missingSecretPlugin}
      client={fixtureClient({ update })}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  await userEvent.click(
    await screen.findByRole("menuitem", { name: "更新最新版本" }),
  );
  await waitFor(() =>
    expect(notify).toHaveBeenCalledWith(
      expect.objectContaining({
        title: expect.stringMatching(/不要重复提交/u),
      }),
    ),
  );
  notify.mockRestore();
  expect(update).toHaveBeenCalledTimes(1);
  expect(
    screen.queryByText(/secret should never show/u),
  ).not.toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: /一键|重复/u }),
  ).not.toBeInTheDocument();
});
it("installs a generic package with its authoritative revision", async () => {
  const install = jest.fn().mockResolvedValue({ operationId: "op" });
  const registered = jest.fn();
  render(
    <PluginDetail
      plugin={plugin}
      client={fixtureClient({ install })}
      nativeRuntime
      onRefresh={jest.fn()}
      onOperationStarted={registered}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "安装" }));
  await waitFor(() =>
    expect(install).toHaveBeenCalledWith({
      packageId: "third-package",
      expectedRevision: 3,
      requestId: expect.any(String),
    }),
  );
  expect(registered).toHaveBeenCalledWith({ operationId: "op" });
});
it.each(["repairRequired", "activationPending"] as const)(
  "updates %s through the normal update action without a repair menu",
  async (installationState) => {
    const update = jest
      .fn()
      .mockResolvedValue({ operationId: "update-operation" });
    const retry = jest.fn();
    render(
      <PluginDetail
        plugin={{
          ...plugin,
          enabled: true,
          installationState,
          error: "operationInterrupted",
        }}
        client={fixtureClient({ update, retry })}
        nativeRuntime
        onRefresh={jest.fn()}
      />,
    );
    expect(
      screen.queryByRole("region", { name: "插件状态" }),
    ).not.toBeInTheDocument();
    expect(screen.queryByText(/上次安装因/u)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
    expect(
      screen.queryByRole("menuitem", { name: /修复安装|继续安装|继续本次/u }),
    ).not.toBeInTheDocument();
    await userEvent.click(
      await screen.findByRole("menuitem", { name: "更新最新版本" }),
    );
    await waitFor(() =>
      expect(update).toHaveBeenCalledWith({
        packageId: "third-package",
        expectedRevision: 3,
        requestId: expect.any(String),
      }),
    );
    expect(retry).not.toHaveBeenCalled();
  },
);
it("submits the overall enabled intent and reads status back", async () => {
  const setEnabled = jest.fn().mockResolvedValue(plugin);
  const refresh = jest.fn();
  render(
    <PluginDetail
      plugin={{ ...plugin, installationState: "installed" }}
      client={fixtureClient({ setEnabled })}
      nativeRuntime
      onRefresh={refresh}
    />,
  );
  await userEvent.click(screen.getByRole("switch", { name: "启用插件" }));
  await waitFor(() =>
    expect(setEnabled).toHaveBeenCalledWith(
      expect.objectContaining({
        packageId: "third-package",
        expectedRevision: 3,
        enabled: true,
      }),
    ),
  );
  expect(refresh).toHaveBeenCalledTimes(1);
});
it("does not offer native mutations in browser mode", () => {
  render(
    <PluginDetail
      plugin={plugin}
      client={fixtureClient({})}
      nativeRuntime={false}
      onRefresh={jest.fn()}
    />,
  );
  expect(screen.getByRole("button", { name: "安装" })).toBeDisabled();
  expect(screen.queryByRole("switch")).not.toBeInTheDocument();
});
it("does not carry pending mutation into a replacement package or clear its newer action", async () => {
  let resolveOld!: () => void;
  let resolveNew!: () => void;
  const setEnabled = jest
    .fn()
    .mockImplementationOnce(
      () =>
        new Promise<void>((resolve) => {
          resolveOld = resolve;
        }),
    )
    .mockImplementationOnce(
      () =>
        new Promise<void>((resolve) => {
          resolveNew = resolve;
        }),
    );
  const client = {
    setupResult: () => undefined,
    versions: () => [],
    serverSettings: async () => [],
    previewUninstall: async () => ({ previewId: "test", components: [] }),
    setEnabled,
  } as unknown as PluginClient;
  const refresh = jest.fn();
  const props = { client, nativeRuntime: true, onRefresh: refresh };
  const { rerender } = render(
    <PluginDetail
      {...props}
      plugin={{ ...plugin, installationState: "installed" }}
    />,
  );
  await userEvent.click(screen.getByRole("switch", { name: "启用插件" }));
  rerender(
    <PluginDetail
      {...props}
      plugin={{
        ...plugin,
        packageId: "next-package",
        revision: 4,
        installationState: "installed",
      }}
    />,
  );
  expect(screen.getByRole("switch", { name: "启用插件" })).toBeEnabled();
  await userEvent.click(screen.getByRole("switch", { name: "启用插件" }));
  await act(async () => resolveOld());
  expect(screen.getByRole("switch", { name: "启用插件" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
  await act(async () => resolveNew());
  expect(screen.getByRole("switch", { name: "启用插件" })).toBeEnabled();
});
it("an_uninstall_intent_cannot_change_target_after_package_replacement", async () => {
  let finish!: (value: PluginOperationV3) => void;
  const uninstall = jest.fn(
    () =>
      new Promise<PluginOperationV3>((resolve) => {
        finish = resolve;
      }),
  );
  const props = {
    client: fixtureClient({ uninstall }),
    nativeRuntime: true,
    onRefresh: jest.fn(),
  };
  const { rerender } = render(
    <PluginDetail
      {...props}
      plugin={{ ...plugin, installationState: "installed" }}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "卸载" }));
  expect(uninstall).not.toHaveBeenCalled();
  const confirmation = await screen.findByRole("dialog");
  await userEvent.click(
    within(confirmation).getByRole("button", { name: "卸载" }),
  );
  expect(uninstall).toHaveBeenCalledWith(
    expect.objectContaining({ packageId: plugin.packageId }),
  );
  expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  rerender(
    <PluginDetail
      {...props}
      plugin={{
        ...plugin,
        packageId: "replacement",
        displayName: "Replacement",
        revision: 4,
        installationState: "installed",
      }}
    />,
  );
  await act(async () => finish({ ...installOperation, kind: "uninstall" }));
  expect(uninstall).toHaveBeenCalledTimes(1);
});

it("does not replay a historical failed update when the detail page opens", () => {
  render(
    <PluginDetail
      plugin={{ ...plugin, installationState: "installed" }}
      operation={{
        ...installOperation,
        kind: "update",
        state: "failed",
        stage: "activating",
        error: "operationInterrupted",
      }}
      client={fixtureClient({})}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  expect(screen.queryByText("更新未完成")).not.toBeInTheDocument();
  expect(
    screen.queryByRole("region", { name: "插件状态" }),
  ).not.toBeInTheDocument();
});
