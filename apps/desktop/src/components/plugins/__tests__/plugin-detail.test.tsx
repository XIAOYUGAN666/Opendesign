import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import { PluginDetailPage } from "@/components/plugins/plugins/plugin-detail-page";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
jest.mock("@/components/plugins/plugins/plugin-skills-panel", () => ({
  PluginSkillsPanel: () => null,
}));
import { createPluginAgentClient } from "@/lib/plugins/agent-client";
import type { PluginHostClient } from "@/lib/plugins/client";
import type {
  PluginViewV3,
  PluginOperationV3,
} from "@/lib/plugins/generated/host-contract.v3";
jest.mock("@/lib/plugins/agent-client", () => ({
  ...jest.requireActual("@/lib/plugins/agent-client"),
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
it("shows overview points and capabilities separately from information links", async () => {
  const openLink = jest.fn().mockResolvedValue(undefined);
  render(
    <PluginDetail
      plugin={{
        ...plugin,
        presentation: {
          ...plugin.presentation,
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
      client={{ openLink } as unknown as PluginHostClient}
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
  expect(within(overview).getByText("Structural modeling")).toBeVisible();
  expect(
    within(overview).queryByRole("button", { name: "网站" }),
  ).not.toBeInTheDocument();
  const info = screen.getByRole("region", { name: "信息" });
  await userEvent.click(within(info).getByRole("button", { name: "网站" }));
  expect(openLink).toHaveBeenCalledWith({
    packageId: "third-package",
    presentationDigest: "sha256:fixture",
    linkRole: "websiteURL",
  });
  expect(within(info).getByRole("button", { name: "支持" })).toBeVisible();
});
it("separates overview, connector, and metadata without redundant status cards", () => {
  render(
    <PluginDetail
      plugin={{
        ...plugin,
        pluginVersion: "1.2.3",
        presentation: { ...plugin.presentation, author: "OpenDesign team" },
      }}
      client={{} as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  const sidebar = screen.getByRole("complementary", { name: "插件详情" });
  expect(
    within(sidebar)
      .getAllByRole("heading")
      .map((heading) => heading.textContent),
  ).toEqual(["概览", "软件连接", "管理权限", "信息"]);
  expect(
    within(screen.getByRole("region", { name: "概览" })).getByText(
      "Engineering tools",
    ),
  ).toBeVisible();
  const info = screen.getByRole("region", { name: "信息" });
  expect(within(info).getByText("OpenDesign team")).toBeVisible();
  expect(within(info).getByText("engineering")).toBeVisible();
  expect(within(info).getByText("1.2.3")).toBeVisible();
  expect(screen.queryByLabelText("插件状态")).not.toBeInTheDocument();
  expect(screen.queryByText("MCP", { exact: true })).not.toBeInTheDocument();
  expect(
    screen.queryByText("工程连接", { exact: true }),
  ).not.toBeInTheDocument();
});
it("test_installed_without_software_is_not_install_failure", async () => {
  render(
    <PluginDetail
      plugin={{
        ...plugin,
        installationState: "installed",
        enabled: true,
        softwareConnection: {
          state: "disconnected",
          reason: "softwareNotRunning",
          retryDisposition: "userAction",
        },
      }}
      client={{} as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  expect(await screen.findByRole("menuitem", { name: "更新" })).toBeVisible();
  expect(
    screen.getByText("本机软件未启动，请启动后点击重新连接。"),
  ).toBeVisible();
  expect(screen.getAllByRole("switch")).toHaveLength(1);
  expect(screen.queryByText(/安装失败/u)).not.toBeInTheDocument();
});
it("does not request removed tool metadata or report a disconnected Agent after successful uninstall", async () => {
  const tools = jest.fn().mockRejectedValue({ category: "agentUnavailable" });
  const preferences = jest.fn().mockResolvedValue({ tools: [], revision: 0 });
  jest
    .mocked(createPluginAgentClient)
    .mockReturnValue({ tools, preferences } as unknown as ReturnType<
      typeof createPluginAgentClient
    >);
  render(
    <PluginDetail
      plugin={plugin}
      operation={{ ...installOperation, kind: "uninstall" }}
      client={{} as PluginHostClient}
      nativeRuntime
      connection={connection}
      onRefresh={jest.fn()}
    />,
  );
  await act(async () => {
    await Promise.resolve();
  });
  expect(tools).not.toHaveBeenCalled();
  expect(preferences).not.toHaveBeenCalled();
  expect(screen.getByText("卸载完成。")).toBeVisible();
  expect(screen.queryByText(/Agent Server 未连接/u)).not.toBeInTheDocument();
});
it.each([false, true])(
  "retries failed metadata on the same Host CAS, preserving action errors: %s",
  async (actionError) => {
    let finish!: (value: typeof runtimeTools) => void;
    const tools = jest
      .fn()
      .mockRejectedValueOnce({ category: "agentUnavailable" })
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            finish = resolve;
          }),
      );
    jest.mocked(createPluginAgentClient).mockReturnValue({
      tools,
      preferences: jest.fn().mockResolvedValue({ tools: [], revision: 0 }),
    } as unknown as ReturnType<typeof createPluginAgentClient>);
    const props = {
      client: {
        update: jest.fn().mockRejectedValue({ category: "resultUnknown" }),
      } as unknown as PluginHostClient,
      nativeRuntime: true,
      connection,
      onRefresh: jest.fn(),
    };
    const view = render(
      <PluginDetail {...props} plugin={missingSecretPlugin} />,
    );
    expect(await screen.findByText(/Agent Server 未连接/u)).toBeVisible();
    view.rerender(
      <PluginDetail {...props} plugin={{ ...missingSecretPlugin }} />,
    );
    await waitFor(() => expect(tools).toHaveBeenCalledTimes(2));
    if (actionError) {
      await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
      await userEvent.click(
        await screen.findByRole("menuitem", { name: "更新" }),
      );
      expect(await screen.findByText(/不要重复提交/u)).toBeVisible();
    }
    await act(async () => {
      finish(runtimeTools);
    });
    await waitFor(() =>
      expect(
        screen.queryByText(/Agent Server 未连接/u),
      ).not.toBeInTheDocument(),
    );
    if (actionError) expect(screen.getByText(/不要重复提交/u)).toBeVisible();
    view.rerender(
      <PluginDetail {...props} plugin={{ ...missingSecretPlugin }} />,
    );
    await act(async () => {
      await Promise.resolve();
    });
    expect(tools).toHaveBeenCalledTimes(2);
  },
);
it("refreshes failed metadata when the same installation operation completes", async () => {
  const tools = jest
    .fn()
    .mockRejectedValueOnce({ category: "agentUnavailable" })
    .mockResolvedValue(runtimeTools);
  jest.mocked(createPluginAgentClient).mockReturnValue({
    tools,
    preferences: jest.fn().mockResolvedValue({ tools: [], revision: 0 }),
  } as unknown as ReturnType<typeof createPluginAgentClient>);
  const props = {
    plugin: missingSecretPlugin,
    client: {} as PluginHostClient,
    nativeRuntime: true,
    connection,
    onRefresh: jest.fn(),
  };
  const view = render(
    <PluginDetail
      {...props}
      operation={{
        ...installOperation,
        state: "running",
        stage: "reconciling",
      }}
    />,
  );
  expect(await screen.findByText(/Agent Server 未连接/u)).toBeVisible();
  view.rerender(<PluginDetail {...props} operation={installOperation} />);
  await waitFor(() => expect(tools).toHaveBeenCalledTimes(2));
  await waitFor(() =>
    expect(screen.queryByText(/Agent Server 未连接/u)).not.toBeInTheDocument(),
  );
  view.rerender(
    <PluginDetail
      {...props}
      operation={{ ...installOperation, revision: 3 }}
    />,
  );
  await act(async () => {
    await Promise.resolve();
  });
  expect(tools).toHaveBeenCalledTimes(2);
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
      client={{} as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
      onRetryUninstall={retry}
    />,
  );
  expect(screen.getByRole("button", { name: "重试本次卸载" })).toBeEnabled();
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  expect(await screen.findByRole("menuitem", { name: "更新" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
  expect(screen.getByRole("menuitem", { name: /^卸载$/u })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
  expect(
    screen.queryByRole("button", { name: "重试激活" }),
  ).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "重试本次卸载" }));
  expect(retry).toHaveBeenCalledWith("removal");
});
it("keeps authoritative package errors visible", () => {
  render(
    <PluginDetail
      plugin={{ ...plugin, error: "tampered" }}
      client={{} as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  expect(screen.getByText(/已安装内容与发布记录不一致/u)).toBeVisible();
});
it("test_explicit_install_missing_secret_requests_configuration_once", async () => {
  const prompt = jest.fn();
  const client = {
    install: jest.fn().mockResolvedValue(installOperation),
    get: jest.fn().mockResolvedValue(missingSecretPlugin),
  } as unknown as PluginHostClient;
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
        client={{} as PluginHostClient}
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
      install: jest.fn().mockResolvedValue(installOperation),
      get: jest.fn().mockResolvedValue(view),
    } as unknown as PluginHostClient;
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
    install: jest
      .fn()
      .mockResolvedValue({ ...installOperation, state: "queued" }),
    get: jest.fn().mockResolvedValue(missingSecretPlugin),
  } as unknown as PluginHostClient;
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
      install: jest.fn().mockImplementation(
        () =>
          new Promise((resolve) => {
            finish = resolve;
          }),
      ),
      get: jest.fn().mockResolvedValue(missingSecretPlugin),
    } as unknown as PluginHostClient;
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
    install: jest.fn().mockImplementation(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    ),
    get: jest.fn().mockResolvedValue(missingSecretPlugin),
  } as unknown as PluginHostClient;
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
      install: jest.fn().mockResolvedValue({ ...installOperation, state }),
      get: jest.fn(),
    } as unknown as PluginHostClient;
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
      install: jest.fn().mockResolvedValue(installOperation),
      get: jest.fn().mockResolvedValue(view),
    } as unknown as PluginHostClient;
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
  const update = jest.fn().mockRejectedValue({
    category: "resultUnknown",
    message: "secret should never show",
  });
  render(
    <PluginDetail
      plugin={missingSecretPlugin}
      client={{ update } as unknown as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "更新" }));
  expect(await screen.findByText(/不要重复提交/u)).toBeVisible();
  expect(update).toHaveBeenCalledTimes(1);
  expect(
    screen.queryByText(/secret should never show/u),
  ).not.toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: /一键|重复/u }),
  ).not.toBeInTheDocument();
});
it("test_update_busy_opens_existing_thread", async () => {
  const open = jest.fn();
  const tools = jest.fn().mockResolvedValue(runtimeTools);
  jest.mocked(createPluginAgentClient).mockReturnValue({
    tools,
    preferences: jest.fn().mockResolvedValue({ tools: [], revision: 0 }),
  } as unknown as ReturnType<typeof createPluginAgentClient>);
  render(
    <PluginDetail
      plugin={missingSecretPlugin}
      client={
        {
          update: jest.fn().mockRejectedValue({ category: "pluginBusy" }),
        } as unknown as PluginHostClient
      }
      nativeRuntime
      connection={connection}
      onRefresh={jest.fn()}
      onOpenThread={open}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "更新" }));
  await userEvent.click(
    await screen.findByRole("button", { name: "打开正在使用插件的会话 1" }),
  );
  expect(open).toHaveBeenCalledWith(threadId);
  expect(tools).toHaveBeenCalledTimes(2);
});
it("opens the busy Thread after an accepted update fails asynchronously", async () => {
  jest.mocked(createPluginAgentClient).mockReturnValue({
    tools: jest.fn().mockResolvedValue(runtimeTools),
    preferences: jest.fn().mockResolvedValue({ tools: [], revision: 0 }),
  } as unknown as ReturnType<typeof createPluginAgentClient>);
  const open = jest.fn();
  const props = {
    plugin: missingSecretPlugin,
    client: {} as PluginHostClient,
    nativeRuntime: true,
    connection,
    onRefresh: jest.fn(),
    onOpenThread: open,
  };
  const view = render(
    <PluginDetail
      {...props}
      operation={{ ...installOperation, kind: "update", state: "running" }}
    />,
  );
  view.rerender(
    <PluginDetail
      {...props}
      operation={{
        ...installOperation,
        kind: "update",
        state: "failed",
        error: "pluginBusy",
        revision: 3,
      }}
    />,
  );
  await userEvent.click(
    await screen.findByRole("button", { name: "打开正在使用插件的会话 1" }),
  );
  expect(open).toHaveBeenCalledWith(threadId);
});
it("test_disabled_with_active_task_is_explained", async () => {
  jest.mocked(createPluginAgentClient).mockReturnValue({
    tools: jest.fn().mockResolvedValue(runtimeTools),
    preferences: jest.fn().mockResolvedValue({ tools: [], revision: 0 }),
  } as unknown as ReturnType<typeof createPluginAgentClient>);
  render(
    <PluginDetail
      plugin={{ ...missingSecretPlugin, enabled: false }}
      client={{} as PluginHostClient}
      nativeRuntime
      connection={connection}
      onRefresh={jest.fn()}
    />,
  );
  expect(
    await screen.findByText("已关闭，现有任务仍在使用。关闭仅影响新任务。"),
  ).toBeVisible();
});
it.each(["empty", "unavailable"])(
  "reports unlocatable busy threads when %s",
  async (mode) => {
    const tools = jest.fn().mockResolvedValueOnce(runtimeTools);
    if (mode === "empty")
      tools.mockResolvedValueOnce({ ...runtimeTools, activeThreadIds: [] });
    else tools.mockRejectedValueOnce({ category: "agentUnavailable" });
    jest.mocked(createPluginAgentClient).mockReturnValue({
      tools,
      preferences: jest.fn().mockResolvedValue({ tools: [], revision: 0 }),
    } as unknown as ReturnType<typeof createPluginAgentClient>);
    render(
      <PluginDetail
        plugin={missingSecretPlugin}
        client={
          {
            update: jest.fn().mockRejectedValue({ category: "pluginBusy" }),
          } as unknown as PluginHostClient
        }
        nativeRuntime
        connection={connection}
        onRefresh={jest.fn()}
        onOpenThread={jest.fn()}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
    await userEvent.click(
      await screen.findByRole("menuitem", { name: "更新" }),
    );
    expect(await screen.findByText(/当前无法定位占用会话/u)).toBeVisible();
    expect(
      screen.queryByRole("button", { name: /打开正在使用/u }),
    ).not.toBeInTheDocument();
  },
);
it("ignores a late busy thread list after navigating to another package", async () => {
  let finish!: (tools: typeof runtimeTools) => void;
  const tools = jest
    .fn()
    .mockResolvedValueOnce(runtimeTools)
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    )
    .mockResolvedValue(runtimeTools);
  jest.mocked(createPluginAgentClient).mockReturnValue({
    tools,
    preferences: jest.fn().mockResolvedValue({ tools: [], revision: 0 }),
  } as unknown as ReturnType<typeof createPluginAgentClient>);
  const props = {
    client: {
      update: jest.fn().mockRejectedValue({ category: "pluginBusy" }),
    } as unknown as PluginHostClient,
    nativeRuntime: true,
    connection,
    onRefresh: jest.fn(),
    onOpenThread: jest.fn(),
  };
  const view = render(<PluginDetail {...props} plugin={missingSecretPlugin} />);
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "更新" }));
  await waitFor(() => expect(tools).toHaveBeenCalledTimes(2));
  view.rerender(
    <PluginDetail
      {...props}
      plugin={{ ...missingSecretPlugin, packageId: "replacement" }}
    />,
  );
  await act(async () => finish(runtimeTools));
  expect(
    screen.queryByRole("button", { name: /打开正在使用/u }),
  ).not.toBeInTheDocument();
});
it("keeps a new revision busy readback when the old revision mutation rejects late", async () => {
  let rejectOld!: (error: unknown) => void;
  let finishBusy!: (value: typeof runtimeTools) => void;
  const update = jest
    .fn()
    .mockImplementationOnce(
      () =>
        new Promise((_resolve, reject) => {
          rejectOld = reject;
        }),
    )
    .mockRejectedValueOnce({ category: "pluginBusy" });
  const tools = jest
    .fn()
    .mockResolvedValueOnce(runtimeTools)
    .mockResolvedValueOnce(runtimeTools)
    .mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          finishBusy = resolve;
        }),
    );
  jest.mocked(createPluginAgentClient).mockReturnValue({
    tools,
    preferences: jest.fn().mockResolvedValue({ tools: [], revision: 0 }),
  } as unknown as ReturnType<typeof createPluginAgentClient>);
  const props = {
    client: { update } as unknown as PluginHostClient,
    nativeRuntime: true,
    connection,
    onRefresh: jest.fn(),
    onOpenThread: jest.fn(),
  };
  const view = render(<PluginDetail {...props} plugin={missingSecretPlugin} />);
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "更新" }));
  view.rerender(
    <PluginDetail
      {...props}
      plugin={{
        ...missingSecretPlugin,
        revision: missingSecretPlugin.revision + 1,
      }}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "更新" }));
  await waitFor(() => expect(tools).toHaveBeenCalledTimes(3));
  await act(async () => rejectOld({ category: "resultUnknown" }));
  await act(async () => finishBusy(runtimeTools));
  await waitFor(() =>
    expect(
      screen.getByRole("button", { name: "打开正在使用插件的会话 1" }),
    ).toBeVisible(),
  );
});
it("installs a generic package with its authoritative revision", async () => {
  const install = jest.fn().mockResolvedValue({ operationId: "op" });
  const registered = jest.fn();
  render(
    <PluginDetail
      plugin={plugin}
      client={{ install } as unknown as PluginHostClient}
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
  "recovers %s installation explicitly with the current package revision",
  async (installationState) => {
    let complete!: (value: PluginViewV3) => void;
    const retry = jest.fn().mockImplementation(
      () =>
        new Promise<PluginViewV3>((resolve) => {
          complete = resolve;
        }),
    );
    const refresh = jest.fn();
    render(
      <PluginDetail
        plugin={{ ...plugin, enabled: true, installationState }}
        client={{ retry } as unknown as PluginHostClient}
        nativeRuntime
        onRefresh={refresh}
      />,
    );
    expect(retry).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
    const action =
      installationState === "repairRequired" ? "修复安装" : "继续安装";
    const button = await screen.findByRole("menuitem", { name: action });
    await userEvent.click(button);
    expect(retry).toHaveBeenCalledWith({
      packageId: "third-package",
      expectedRevision: 3,
      requestId: expect.any(String),
    });
    await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
    expect(
      await screen.findByRole("menuitem", { name: action }),
    ).toHaveAttribute("aria-disabled", "true");
    expect(retry).toHaveBeenCalledTimes(1);
    await act(async () =>
      complete({ ...plugin, installationState: "installed", revision: 4 }),
    );
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("menuitem", { name: action })).not.toHaveAttribute(
      "aria-disabled",
      "true",
    );
  },
);
it("continues an incomplete native update through the existing typed retry intent", async () => {
  const retry = jest.fn().mockResolvedValue({ ...plugin, revision: 4 });
  const update = jest.fn();
  render(
    <PluginDetail
      plugin={{
        ...plugin,
        enabled: true,
        installationState: "activationPending",
        operationId: installOperation.operationId,
      }}
      operation={{
        ...installOperation,
        kind: "update",
        state: "failed",
        stage: "activating",
        error: "attachmentRejected",
      }}
      client={{ retry, update } as unknown as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  await userEvent.click(
    await screen.findByRole("menuitem", { name: "继续本次更新" }),
  );
  expect(retry).toHaveBeenCalledTimes(1);
  expect(retry).toHaveBeenCalledWith({
    packageId: "third-package",
    expectedRevision: 3,
    requestId: expect.any(String),
  });
  expect(update).not.toHaveBeenCalled();
});
it.each(["install", "update"] as const)(
  "continues a committed %s whose final reconciliation failed after activation",
  async (kind) => {
    const retry = jest.fn().mockResolvedValue({ ...plugin, revision: 4 });
    const install = jest.fn();
    const update = jest.fn();
    await act(async () => {
      render(
        <PluginDetail
          plugin={{
            ...plugin,
            enabled: true,
            installationState: "installed",
            operationId: installOperation.operationId,
          }}
          operation={{
            ...installOperation,
            kind,
            state: "failed",
            stage: "reconciling",
            error: "attachmentRejected",
          }}
          client={{ retry, install, update } as unknown as PluginHostClient}
          nativeRuntime
          onRefresh={jest.fn()}
        />,
      );
    });
    await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
    await userEvent.click(
      await screen.findByRole("menuitem", {
        name: kind === "install" ? "继续本次安装" : "继续本次更新",
      }),
    );
    expect(retry).toHaveBeenCalledTimes(1);
    expect(retry).toHaveBeenCalledWith({
      packageId: "third-package",
      expectedRevision: 3,
      requestId: expect.any(String),
    });
    expect(install).not.toHaveBeenCalled();
    expect(update).not.toHaveBeenCalled();
  },
);
it("shows a refused activation retry without replaying it", async () => {
  const retry = jest.fn().mockRejectedValue({ category: "pluginBusy" });
  render(
    <PluginDetail
      plugin={{ ...plugin, enabled: true, installationState: "repairRequired" }}
      client={{ retry } as unknown as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  await userEvent.click(
    await screen.findByRole("menuitem", { name: "修复安装" }),
  );
  await waitFor(() =>
    expect(screen.getByText(/现有任务仍在使用插件/u)).toBeVisible(),
  );
  expect(retry).toHaveBeenCalledTimes(1);
});
it("disables activation retry outside the native runtime", async () => {
  render(
    <PluginDetail
      plugin={{ ...plugin, installationState: "activationPending" }}
      client={{} as PluginHostClient}
      nativeRuntime={false}
      onRefresh={jest.fn()}
    />,
  );
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  expect(
    await screen.findByRole("menuitem", { name: "继续安装" }),
  ).toHaveAttribute("aria-disabled", "true");
  expect(screen.queryByLabelText("连接凭据")).not.toBeInTheDocument();
});
it("keeps plugin operation errors out of the software connection section", () => {
  render(
    <PluginDetail
      plugin={{ ...plugin, error: "downloadFailed" }}
      client={{} as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  const connection = screen.getByRole("region", { name: "软件连接" });
  const error = screen.getByRole("region", { name: "插件状态" });
  expect(connection).not.toHaveTextContent(error.textContent ?? "");
  expect(screen.getByRole("region", { name: "插件状态" })).toHaveTextContent(
    "下载",
  );
});
it("submits the overall enabled intent and reads status back", async () => {
  const setEnabled = jest.fn().mockResolvedValue(plugin);
  const refresh = jest.fn();
  render(
    <PluginDetail
      plugin={{ ...plugin, installationState: "installed" }}
      client={{ setEnabled } as unknown as PluginHostClient}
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
      client={{} as PluginHostClient}
      nativeRuntime={false}
      onRefresh={jest.fn()}
    />,
  );
  expect(screen.getByRole("button", { name: "安装" })).toBeDisabled();
  expect(screen.getByText("等待连接")).toBeVisible();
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
  const client = { setEnabled } as unknown as PluginHostClient;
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
it("closes an old package uninstall confirmation before a replacement can be submitted", async () => {
  const uninstall = jest.fn();
  const props = {
    client: { uninstall } as unknown as PluginHostClient,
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
  expect(screen.getByRole("alertdialog")).toBeVisible();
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
  expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  expect(uninstall).not.toHaveBeenCalled();
});
