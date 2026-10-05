import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import { createPluginAgentClient } from "@/lib/plugins/agent-client";
import type { PluginHostClient } from "@/lib/plugins/client";

jest.mock("@/lib/plugins/agent-client", () => ({
  createPluginAgentClient: jest.fn(),
}));

it("restores Agent authority after a group preference revision conflict", async () => {
  const user = userEvent.setup();
  const base = browserPluginCatalog[0];
  if (base.detail.kind !== "dlubalRfem") throw new Error("fixture mismatch");
  const plugin = {
    ...base,
    connectorInstanceId: `ci_${"a".repeat(32)}`,
    generation: 4,
    detail: { ...base.detail, attachmentState: "attached" as const },
  };
  const tools = {
    schemaVersion: 1 as const,
    connectorInstanceId: plugin.connectorInstanceId,
    generation: 4,
    revision: 2,
    toolCatalogDigest: `sha256:${"b".repeat(64)}`,
    tools: [
      {
        name: "rfem_read_a",
        nativeToolName: "read_a",
        risk: "read_only" as const,
        enabled: true,
        approval: "ask" as const,
        title: null,
        description: null,
      },
      {
        name: "rfem_read_b",
        nativeToolName: "read_b",
        risk: "read_only" as const,
        enabled: true,
        approval: "ask" as const,
        title: null,
        description: null,
      },
    ],
  };
  const getTools = jest.fn().mockResolvedValue(tools);
  const setPreferences = jest
    .fn()
    .mockRejectedValue({ category: "preferenceConflict" });
  jest
    .mocked(createPluginAgentClient)
    .mockReturnValue({ getTools, setPreferences } as ReturnType<
      typeof createPluginAgentClient
    >);
  const client = {
    get: jest.fn().mockResolvedValue(plugin),
  } as unknown as PluginHostClient;

  render(
    <PluginDetail
      client={client}
      connection={{
        agentServerUrl: "http://127.0.0.1:8123",
        uiAccessToken: "token",
        assistantId: "agent",
      }}
      nativeRuntime={false}
      onRefresh={jest.fn(async () => undefined)}
      plugin={plugin}
    />,
  );
  await screen.findByRole("button", { name: "禁用只读工具" });
  await user.click(screen.getByRole("button", { name: "禁用只读工具" }));
  await waitFor(() => expect(setPreferences).toHaveBeenCalledTimes(1));
  expect(setPreferences).toHaveBeenCalledWith(
    plugin.connectorInstanceId,
    expect.objectContaining({
      expectedRevision: 2,
      tools: expect.arrayContaining([
        expect.objectContaining({ nativeToolName: "read_a", enabled: false }),
        expect.objectContaining({ nativeToolName: "read_b", enabled: false }),
      ]),
    }),
  );
  await waitFor(() => expect(getTools).toHaveBeenCalledTimes(2));
  expect(screen.getByLabelText("启用 rfem_read_a")).toBeChecked();
  expect(screen.getByLabelText("启用 rfem_read_b")).toBeChecked();
});
