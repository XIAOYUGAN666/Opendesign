import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PluginToolsView } from "@/components/plugins/plugin-tools";
import type { PluginTools } from "@/lib/plugins/agent-client";

describe("PluginToolsView", () => {
  it("does not present signed release metadata as an attached Agent catalog", async () => {
    const user = userEvent.setup();
    render(<PluginToolsView />);

    expect(screen.getByText("工具")).toBeVisible();
    await user.click(screen.getByText("工具"));
    expect(
      screen.getByText("连接器附加到 Agent 后显示实际工具。"),
    ).toBeVisible();
    expect(screen.queryByText("health_check")).not.toBeInTheDocument();
  });

  it("shows actual Rhino discovery and requires an explicit enable while keeping approval visible", async () => {
    const user = userEvent.setup();
    const onPreference = jest.fn();
    const runtime: PluginTools = {
      schemaVersion: 1,
      connectorInstanceId: `ci_${"a".repeat(32)}`,
      generation: 7,
      revision: 3,
      toolCatalogDigest: `sha256:${"b".repeat(64)}`,
      tools: [
        "run_command",
        "execute_rhinoscript_python_code",
        "execute_rhinocommon_csharp_code",
        "get_document_summary",
      ].map((nativeToolName) => ({
        name: nativeToolName,
        nativeToolName,
        enabled: nativeToolName === "get_document_summary",
        approval: "ask",
        title: null,
        description: null,
      })),
    };

    render(<PluginToolsView onPreference={onPreference} runtime={runtime} />);

    expect(screen.getByText("工具 (4)")).toBeVisible();
    expect(screen.getByText("get_document_summary")).not.toBeVisible();
    await user.click(screen.getByText("工具 (4)"));

    for (const name of [
      "run_command",
      "execute_rhinoscript_python_code",
      "execute_rhinocommon_csharp_code",
      "get_document_summary",
    ]) {
      expect(screen.getByText(name)).toBeVisible();
      expect(screen.getByLabelText(`${name} 审批偏好`)).toHaveValue("ask");
    }
    expect(
      screen.getByText("高风险工具；启用后仍按当前权限与审批策略执行。"),
    ).toBeVisible();
    expect(screen.getByLabelText("启用 run_command")).not.toBeChecked();

    await user.click(screen.getByLabelText("启用 run_command"));

    expect(onPreference).toHaveBeenCalledWith("run_command", true, "ask");

    await user.type(
      screen.getByRole("searchbox", { name: "搜索工具" }),
      "summary",
    );
    expect(screen.getByText("get_document_summary")).toBeVisible();
    expect(screen.queryByText("run_command")).not.toBeInTheDocument();
  });
});
