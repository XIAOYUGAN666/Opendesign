import { render, screen, within } from "@testing-library/react";
import { PluginDetailPage } from "@/components/plugins/plugins/plugin-detail-page";
import userEvent from "@testing-library/user-event";
import { PluginItem } from "@/components/plugins/plugins/plugin-item";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";
jest.mock("@/components/plugins/plugins/plugin-skills-panel", () => ({
  PluginSkillsPanel: () => null,
}));

it("shows the same connector-owned software state in list and detail", async () => {
  const plugin = {
    ...browserPluginCatalog[0],
    enabled: true,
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
      <PluginDetailPage
        onClose={jest.fn()}
        plugin={plugin}
        client={{} as PluginHostClient}
        nativeRuntime
        onRefresh={jest.fn()}
      />
    </>,
  );
  expect(
    within(
      screen
        .getByRole("button", { name: "Dlubal RFEM" })
        .closest('[data-slot="item"]') as HTMLElement,
    ).getByText("已连接"),
  ).toBeVisible();
  expect(
    screen.queryByRole("region", { name: "软件连接" }),
  ).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  expect(
    await screen.findByRole("menuitem", { name: "重新连接" }),
  ).toBeVisible();
});

it("shows the connector's hard reason without inferring Agent readiness", async () => {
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
    <PluginDetailPage
      onClose={jest.fn()}
      plugin={plugin}
      client={{} as PluginHostClient}
      nativeRuntime
      onRefresh={jest.fn()}
    />,
  );
  expect(screen.getByTitle(/未检测到软件内连接组件/u)).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "插件操作" }));
  expect(
    await screen.findByRole("menuitem", { name: "重新连接" }),
  ).toBeVisible();
});
