import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginDetail } from "@/components/plugins/plugins/plugin-detail";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import { createPluginAgentClient } from "@/lib/plugins/agent-client";
import type { PluginHostClient } from "@/lib/plugins/client";
jest.mock("@/lib/plugins/agent-client", () => ({
  createPluginAgentClient: jest.fn(),
}));
it("reads Agent preferences back after a revision conflict without optimistic permission", async () => {
  const identity = {
    packageId: "rhino",
    sourceIdentity: "github:XIAOYUGAN666/opendesign-plugins" as const,
  };
  const fingerprint = `sha256:${"a".repeat(64)}`;
  const tools = {
    schemaVersion: 2 as const,
    identity,
    revision: 1,
    toolCatalogDigest: fingerprint,
    activeThreadIds: [],
    tools: [
      {
        name: "inspect",
        title: null,
        description: null,
        semanticFingerprint: fingerprint,
        inputSchema: {},
        outputSchema: null,
        annotations: null,
        icons: null,
        execution: null,
        _meta: null,
      },
    ],
  };
  const preferences = jest.fn().mockResolvedValue({
    schemaVersion: 2,
    identity,
    revision: 4,
    tools: [
      {
        nativeToolName: "inspect",
        semanticFingerprint: fingerprint,
        permission: "ask",
      },
    ],
  });
  const updatePreferences = jest
    .fn()
    .mockRejectedValue({ category: "preferenceConflict" });
  jest.mocked(createPluginAgentClient).mockReturnValue({
    tools: jest.fn().mockResolvedValue(tools),
    preferences,
    updatePreferences,
    endTask: jest.fn(),
    readEndTask: jest.fn(),
  });
  render(
    <PluginDetail
      plugin={{ ...browserPluginCatalog[1], installationState: "installed" }}
      client={{} as PluginHostClient}
      connection={{
        agentServerUrl: "http://127.0.0.1:8123",
        uiAccessToken: "token",
        assistantId: "agent",
      }}
      nativeRuntime={false}
      onRefresh={jest.fn()}
    />,
  );
  const select = await screen.findByRole("combobox");
  await userEvent.selectOptions(select, "allow");
  await waitFor(() => expect(updatePreferences).toHaveBeenCalledTimes(1));
  expect(updatePreferences).toHaveBeenCalledWith(
    "rhino",
    expect.objectContaining({
      expectedRevision: 4,
      identity,
      tools: [
        {
          nativeToolName: "inspect",
          semanticFingerprint: fingerprint,
          permission: "allow",
        },
      ],
    }),
  );
  await waitFor(() => expect(preferences).toHaveBeenCalledTimes(2));
  expect(select).toHaveValue("ask");
});
