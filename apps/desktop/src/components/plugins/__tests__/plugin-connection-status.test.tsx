import { render, screen, within } from "@testing-library/react";
import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import { PluginItem } from "@/components/plugins/plugins/plugin-item";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";
jest.mock("@/components/plugins/plugins/plugin-skills-panel", () => ({
  PluginSkillsPanel: () => null,
}));

it("shows the same connector-owned software state in list and detail", () => {
  const plugin = {
    ...browserPluginCatalog[0],
    installationState: "installed" as const,
    softwareConnection: {
      state: "connected" as const,
      reason: "none" as const,
      retryDisposition: "automatic" as const,
      lastCheckedAt: 1000,
      lastVerifiedAt: 1000,
    },
  };
  render(
    <>
      <PluginItem plugin={plugin} onSelect={jest.fn()} />
      <PluginDetail
        plugin={plugin}
        client={{} as PluginHostClient}
        nativeRuntime
        onRefresh={jest.fn()}
      />
    </>,
  );
  expect(
    within(screen.getByRole("button", { name: /Dlubal RFEM/u })).getByText(
      "已连接",
    ),
  ).toBeVisible();
  const connector = screen.getByRole("region", { name: "软件连接" });
  expect(within(connector).getByText("已连接")).toBeVisible();
  expect(
    within(connector).getByRole("button", { name: "重新连接" }),
  ).toBeVisible();
});

it("shows the connector's hard reason without inferring Agent readiness", () => {
  const plugin = {
    ...browserPluginCatalog[1],
    enabled: true,
    engineeringReady: true,
    mcpReady: true,
    installationState: "installed" as const,
    softwareConnection: {
      state: "disconnected" as const,
      reason: "nativeComponentUnavailable" as const,
      retryDisposition: "userAction" as const,
    },
  };
  render(
    <PluginDetail
      plugin={plugin}
      client={{} as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  expect(screen.getByText(/未检测到软件内连接组件/u)).toBeVisible();
  expect(screen.getByRole("button", { name: "重新连接" })).toBeVisible();
});
