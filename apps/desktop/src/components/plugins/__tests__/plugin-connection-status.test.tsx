import { render, screen, within } from "@testing-library/react";
import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import { PluginItem } from "@/components/plugins/plugins/plugin-item";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";
jest.mock("@/components/plugins/plugins/plugin-skills-panel", () => ({
  PluginSkillsPanel: () => null,
}));

it.each([
  ["fresh", "已连接"],
  ["stale", "待确认"],
  ["unknown", "待确认"],
] as const)(
  "shows the same RFEM status in list and detail when %s",
  (freshness, label) => {
    const plugin = {
      ...browserPluginCatalog[0],
      enabled: true,
      installationState: "installed" as const,
      engineeringReady: true,
      mcpReady: true,
      connectionSettings: {
        state: "connected" as const,
        secretSlots: [],
        observation: { freshness, lastVerifiedAt: 1000, lastCheckedAt: 1000 },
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
        label,
      ),
    ).toBeVisible();
    const connector = screen.getByRole("region", { name: "连接器" });
    expect(within(connector).getByText(label)).toBeVisible();
    expect(
      within(connector).getByRole("button", { name: "重新连接" }),
    ).toBeVisible();
  },
);
