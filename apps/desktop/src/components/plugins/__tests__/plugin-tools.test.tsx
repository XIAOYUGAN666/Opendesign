import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginToolsPanel } from "@/components/plugins/plugins/plugin-tools-panel";
import type { components } from "@/lib/plugins/generated/agent-contract";
const identity = {
  packageId: "third-package",
  sourceIdentity: "github:XIAOYUGAN666/opendesign-plugins" as const,
};
const tool = {
  name: "inspect",
  title: "Inspect model",
  description: "Read geometry",
  semanticFingerprint: `sha256:${"a".repeat(64)}`,
  inputSchema: {},
  outputSchema: null,
  annotations: null,
  execution: null,
  icons: null,
  _meta: null,
};
const runtime: components["schemas"]["PluginToolsV2"] = {
  schemaVersion: 2,
  identity,
  revision: 1,
  activeThreadIds: [],
  toolCatalogDigest: `sha256:${"b".repeat(64)}`,
  tools: [tool],
};
const preferences: components["schemas"]["PreferenceResponseV2"] = {
  schemaVersion: 2,
  identity,
  revision: 4,
  tools: [
    {
      nativeToolName: tool.name,
      semanticFingerprint: tool.semanticFingerprint,
      permission: "ask",
    },
  ],
};
it("shows declarations and submits one of three permissions", async () => {
  const onPreference = jest.fn();
  render(
    <PluginToolsPanel
      runtime={runtime}
      preferences={preferences}
      onPreference={onPreference}
    />,
  );
  expect(screen.getByText("Inspect model")).toBeVisible();
  const select = screen.getByRole("combobox", { name: "inspect 审批偏好" });
  expect(
    screen.getAllByRole("option").map((option) => option.getAttribute("value")),
  ).toEqual(["disabled", "ask", "allow"]);
  await userEvent.selectOptions(select, "allow");
  expect(onPreference).toHaveBeenCalledWith({
    nativeToolName: "inspect",
    semanticFingerprint: tool.semanticFingerprint,
    permission: "allow",
  });
  expect(screen.getByText(/允许仍受安全硬限制/u)).toBeVisible();
});
it("does not apply stale fingerprint permission", () => {
  render(
    <PluginToolsPanel
      runtime={runtime}
      preferences={{
        ...preferences,
        tools: [
          {
            ...preferences.tools[0],
            semanticFingerprint: "other",
            permission: "allow",
          },
        ],
      }}
    />,
  );
  expect(screen.getByRole("combobox")).toHaveValue("ask");
  expect(screen.getByText(/工具版本或风险已变化/u)).toBeVisible();
});
