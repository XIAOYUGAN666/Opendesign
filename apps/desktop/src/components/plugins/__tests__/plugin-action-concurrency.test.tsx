import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import { createPluginAgentClient } from "@/lib/plugins/agent-client";
import type { PluginHostClient } from "@/lib/plugins/client";
jest.mock("@/components/plugins/plugins/plugin-skills-panel", () => ({
  PluginSkillsPanel: () => null,
}));
import type {
  PluginConfigurationV1,
  PluginViewV3,
} from "@/lib/plugins/generated/host-contract.v3";
import type { PluginQuickActionRunner } from "@/hooks/use-plugin-lifecycle";

jest.mock("@/lib/plugins/agent-client", () => ({
  createPluginAgentClient: jest.fn(),
}));
const identity = {
  packageId: "dlubal-rfem",
  sourceIdentity: "github:XIAOYUGAN666/opendesign-plugins" as const,
};
const fingerprint = `sha256:${"a".repeat(64)}`;
const slot = {
  componentId: "connector",
  fieldId: "api-key",
  configured: true,
  requiredForEngineering: true,
  revision: 1,
};
const plugin: PluginViewV3 = {
  schemaVersion: 3,
  packageId: identity.packageId,
  displayName: "Dlubal RFEM",
  revision: 3,
  enabled: true,
  engineeringReady: false,
  mcpReady: true,
  installationState: "installed",
  presentation: {
    name: "Dlubal RFEM",
    category: "engineering",
    iconKey: "generic",
  },
  secretSlots: [slot],
  softwareConnection: {
    state: "disconnected",
    reason: "softwareNotRunning",
    retryDisposition: "userAction",
  },
};
const config: PluginConfigurationV1 = {
  schemaVersion: 1,
  packageId: plugin.packageId,
  revision: 1,
  effectiveResourceRevision: 1,
  pendingApply: false,
  configurationSchema: {
    type: "object",
    properties: {
      "api-key": {
        type: "string",
        title: "Dlubal API Key",
        format: "password",
        writeOnly: true,
      },
    },
  },
  ordinarySchema: { type: "object", properties: {} },
  values: {},
  secretSlots: [slot],
};
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}
function scenario() {
  const connectionAttempt = deferred<PluginViewV3>();
  const permission = deferred<void>();
  let currentPlugin = plugin;
  let saved = false;
  const preferences = jest.fn(async () => ({
    schemaVersion: 2 as const,
    identity,
    revision: saved ? 5 : 4,
    tools: [
      {
        nativeToolName: "inspect",
        semanticFingerprint: fingerprint,
        permission: saved ? ("allow" as const) : ("ask" as const),
      },
    ],
  }));
  const agent = {
    tools: jest.fn(async () => ({
      schemaVersion: 2 as const,
      identity,
      revision: 1,
      toolCatalogDigest: fingerprint,
      activeThreadIds: [],
      tools: [
        {
          name: "inspect",
          title: null,
          description: "Inspect geometry",
          semanticFingerprint: fingerprint,
          inputSchema: {},
          outputSchema: null,
          annotations: null,
          icons: null,
          execution: null,
          _meta: null,
        },
      ],
    })),
    preferences,
    updatePreferences: jest.fn(async () => {
      await permission.promise;
      saved = true;
      return preferences();
    }),
    endTask: jest.fn(),
    readEndTask: jest.fn(),
  };
  jest.mocked(createPluginAgentClient).mockReturnValue(agent);
  const client = {
    get: jest.fn(async () => currentPlugin),
    getConfiguration: jest.fn(async () => config),
    connect: jest.fn(async () => {
      currentPlugin = await connectionAttempt.promise;
      return currentPlugin;
    }),
  };
  function Harness() {
    const [view, setView] = useState(plugin);
    const [pending, setPending] = useState(false);
    const quickAction: PluginQuickActionRunner = async (_packageId, action) => {
      setPending(true);
      try {
        return await action();
      } finally {
        setPending(false);
      }
    };
    return (
      <PluginDetail
        plugin={view}
        client={client as unknown as PluginHostClient}
        nativeRuntime
        connection={{
          agentServerUrl: "http://127.0.0.1:8123",
          uiAccessToken: "fixture",
          assistantId: "agent",
        }}
        quickActionPending={pending}
        onRunQuickAction={quickAction}
        onRefresh={async () => setView(currentPlugin)}
      />
    );
  }
  render(<Harness />);
  return {
    agent,
    client,
    connectionAttempt,
    permission,
    setCurrentPlugin: (value: PluginViewV3) => {
      currentPlugin = value;
    },
  };
}
it("reads the current host revision before a new connector request", async () => {
  const { client, connectionAttempt, setCurrentPlugin } = scenario();
  await userEvent.click(
    await screen.findByRole("button", { name: "插件操作" }),
  );
  setCurrentPlugin({ ...plugin, revision: 4 });
  await userEvent.click(
    await screen.findByRole("menuitem", { name: "重新连接" }),
  );
  await waitFor(() => expect(client.connect).toHaveBeenCalledTimes(1));
  expect(client.connect).toHaveBeenCalledWith(
    expect.objectContaining({ expectedRevision: 4 }),
  );
  await act(async () => connectionAttempt.resolve({ ...plugin, revision: 4 }));
});
it("keeps permissions independent of software connection and settles a save across a Host revision change", async () => {
  const { agent, client, connectionAttempt, permission } = scenario();
  await userEvent.click(
    await screen.findByRole("button", { name: "写入/删除工具 (1)" }),
  );
  await userEvent.click(
    await screen.findByRole("button", { name: "插件操作" }),
  );
  await userEvent.click(
    await screen.findByRole("menuitem", { name: "重新连接" }),
  );
  await waitFor(() => expect(client.connect).toHaveBeenCalledTimes(1));
  expect(screen.getByRole("button", { name: "插件操作" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "插件操作" })).toBeDisabled();
  const group = screen.getByRole("group", { name: "inspect 审批偏好" });
  expect(within(group).getByRole("button", { name: "允许" })).toBeEnabled();
  expect(screen.getByRole("searchbox", { name: "搜索工具" })).toBeEnabled();
  await userEvent.click(within(group).getByRole("button", { name: "允许" }));
  await waitFor(() => expect(agent.updatePreferences).toHaveBeenCalledTimes(1));
  expect(within(group).getByRole("button", { name: "允许" })).toBeDisabled();
  await act(async () =>
    connectionAttempt.resolve({
      ...plugin,
      revision: 4,
      engineeringReady: true,
      softwareConnection: {
        state: "connected",
        reason: "none",
        retryDisposition: "automatic",
      },
    }),
  );
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "插件操作" })).toBeEnabled(),
  );
  await waitFor(() => expect(agent.tools).toHaveBeenCalledTimes(2));
  expect(
    within(screen.getByRole("group", { name: "inspect 审批偏好" })).getByRole(
      "button",
      { name: "允许" },
    ),
  ).toBeDisabled();
  await act(async () => permission.resolve());
  await waitFor(() =>
    expect(
      within(screen.getByRole("group", { name: "inspect 审批偏好" })).getByRole(
        "button",
        { name: "允许" },
      ),
    ).toHaveAttribute("aria-pressed", "true"),
  );
  expect(
    within(screen.getByRole("group", { name: "inspect 审批偏好" })).getByRole(
      "button",
      { name: "允许" },
    ),
  ).toBeEnabled();
  expect(agent.updatePreferences).toHaveBeenCalledTimes(1);
});
