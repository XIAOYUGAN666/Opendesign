import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PluginToolsPanel } from "@/components/plugins/plugins/plugin-tools-panel";
import type { PluginTools } from "@/lib/plugins/agent-client";

const runtime: PluginTools = {
  schemaVersion: 1,
  connectorInstanceId: `ci_${"a".repeat(32)}`,
  generation: 7,
  revision: 3,
  toolCatalogDigest: `sha256:${"b".repeat(64)}`,
  tools: [
    {
      name: "rhino_run_command",
      nativeToolName: "run_command",
      risk: "read_only",
      enabled: true,
      approval: "ask",
      title: "Read summary",
      description: "Read only by discovery, despite name.",
    },
    {
      name: "rhino_safe_name",
      nativeToolName: "safe_name",
      risk: "destructive",
      enabled: false,
      approval: "block",
      title: "Delete geometry",
      description: "Deletes selected objects.",
    },
    {
      name: "rhino_write",
      nativeToolName: "write",
      risk: "write",
      enabled: true,
      approval: "ask",
      title: null,
      description: null,
    },
    {
      name: "rhino_unknown",
      nativeToolName: "unknown",
      risk: "unknown",
      enabled: true,
      approval: "ask",
      title: null,
      description: null,
    },
  ],
};

describe("PluginToolsPanel", () => {
  it("shows the Agent disconnected state without invented tools", () => {
    render(<PluginToolsPanel />);
    expect(
      screen.getByText("连接器附加到 Agent 后显示实际工具。"),
    ).toBeVisible();
    expect(screen.queryByText("run_command")).not.toBeInTheDocument();
  });

  it("groups by Agent discovery risk and sends one group preference intent", async () => {
    const user = userEvent.setup();
    const onGroupPreference = jest.fn();
    render(
      <PluginToolsPanel
        runtime={runtime}
        onGroupPreference={onGroupPreference}
      />,
    );

    expect(screen.getByRole("group", { name: "只读工具" })).toHaveTextContent(
      "Read summary",
    );
    expect(screen.getByRole("group", { name: "高风险工具" })).toHaveTextContent(
      "Delete geometry",
    );
    expect(
      screen.getByRole("group", { name: "未知风险工具" }),
    ).toHaveTextContent("rhino_unknown");
    expect(screen.getByLabelText("rhino_safe_name 审批偏好")).toHaveValue(
      "block",
    );

    await user.click(screen.getByRole("button", { name: "禁用高风险工具" }));
    expect(onGroupPreference).toHaveBeenCalledTimes(1);
    expect(onGroupPreference).toHaveBeenCalledWith([
      { nativeToolName: "safe_name", enabled: false, approval: "block" },
    ]);
  });

  it("searches names and descriptions without changing enabled or approval", async () => {
    const user = userEvent.setup();
    const onPreference = jest.fn();
    render(<PluginToolsPanel runtime={runtime} onPreference={onPreference} />);
    await user.type(
      screen.getByRole("searchbox", { name: "搜索工具" }),
      "geometry",
    );
    expect(screen.getByText("Delete geometry")).toBeVisible();
    expect(screen.queryByText("Read summary")).not.toBeInTheDocument();
    await user.click(screen.getByLabelText("启用 rhino_safe_name"));
    expect(onPreference).toHaveBeenCalledWith("safe_name", true, "block");
  });
});
