import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginToolsPanel } from "@/components/plugins/plugins/plugin-tools-panel";
import type { components } from "@/lib/plugins/generated/agent-contract";

type Tools = components["schemas"]["PluginToolsV2"];
type Preferences = components["schemas"]["PreferenceResponseV2"];
const identity = {
  packageId: "third-package",
  sourceIdentity: "github:XIAOYUGAN666/opendesign-plugins" as const,
};
const fingerprint = `sha256:${"a".repeat(64)}`;
const baseTool = {
  title: null,
  description: "Read geometry",
  semanticFingerprint: fingerprint,
  inputSchema: {},
  outputSchema: null,
  execution: null,
  icons: null,
  _meta: null,
};
const annotations = (readOnlyHint: boolean | null) => ({
  readOnlyHint,
  destructiveHint: null,
  idempotentHint: null,
  openWorldHint: null,
  title: null,
});
const runtime: Tools = {
  schemaVersion: 2,
  identity,
  revision: 1,
  activeThreadIds: [],
  toolCatalogDigest: fingerprint,
  tools: [
    {
      ...baseTool,
      name: "read_a",
      title: "Read A",
      annotations: annotations(true),
    },
    {
      ...baseTool,
      name: "read_b",
      title: "Read B",
      annotations: annotations(true),
    },
    { ...baseTool, name: "write", annotations: annotations(false) },
    { ...baseTool, name: "unknown", annotations: annotations(null) },
    { ...baseTool, name: "read_named_but_unknown", annotations: null },
  ],
};
const preferences: Preferences = {
  schemaVersion: 2,
  identity,
  revision: 4,
  tools: runtime.tools.map((tool) => ({
    nativeToolName: tool.name,
    semanticFingerprint: fingerprint,
    permission: "ask",
  })),
};
const group = (name: string) =>
  screen.getByRole("combobox", { name: `${name}整组权限` });
const permissions = (name: string) =>
  screen.getByRole("group", { name: `${name} 审批偏好` });

it("shows the native tool name whether a title is present or absent", async () => {
  render(<PluginToolsPanel runtime={runtime} preferences={preferences} />);
  await userEvent.click(screen.getByRole("button", { name: "只读工具 (2)" }));
  await userEvent.click(
    screen.getByRole("button", { name: "写入/删除工具 (3)" }),
  );
  expect(screen.getAllByText("read_a")).toHaveLength(1);
  expect(screen.queryByText("Read A")).not.toBeInTheDocument();
  expect(screen.getAllByText("write")).toHaveLength(1);
});

it("does not use an undisplayed title to match the tool search", async () => {
  render(<PluginToolsPanel runtime={runtime} preferences={preferences} />);
  await userEvent.type(screen.getByRole("searchbox"), "Read A");
  expect(screen.getByText("没有匹配的工具。")).toBeVisible();
});

it("classifies only explicit readOnlyHint true as read and folds independently", async () => {
  render(
    <PluginToolsPanel
      runtime={runtime}
      preferences={preferences}
      onPreference={jest.fn()}
    />,
  );
  expect(screen.getByRole("button", { name: "只读工具 (2)" })).toHaveAttribute(
    "aria-expanded",
    "false",
  );
  await userEvent.click(screen.getByRole("button", { name: "只读工具 (2)" }));
  expect(permissions("read_a")).toBeVisible();
  expect(
    screen.queryByRole("group", { name: "write 审批偏好" }),
  ).not.toBeInTheDocument();
  await userEvent.click(
    screen.getByRole("button", { name: "写入/删除工具 (3)" }),
  );
  expect(permissions("read_named_but_unknown")).toBeVisible();
  expect(permissions("read_a")).toBeVisible();
});
it.each(["disabled", "ask", "allow"] as const)(
  "summarizes uniform %s permissions",
  (permission) => {
    render(
      <PluginToolsPanel
        runtime={runtime}
        preferences={{
          ...preferences,
          tools: preferences.tools.map((item) => ({ ...item, permission })),
        }}
      />,
    );
    expect(group("只读工具")).toHaveTextContent(
      { disabled: "禁用", ask: "始终询问", allow: "允许" }[permission],
    );
  },
);
it("shows mixed as a summary and submits a single batch for that group", async () => {
  const onPreference = jest.fn();
  render(
    <PluginToolsPanel
      runtime={runtime}
      preferences={{
        ...preferences,
        tools: preferences.tools.map((item, index) => ({
          ...item,
          permission: index === 0 ? "allow" : "ask",
        })),
      }}
      onPreference={onPreference}
    />,
  );
  expect(group("只读工具")).toHaveTextContent("混合");
  await userEvent.click(group("只读工具"));
  await userEvent.keyboard("{ArrowDown}");
  expect(
    screen.queryByRole("option", { name: "混合" }),
  ).not.toBeInTheDocument();
  await userEvent.click(await screen.findByRole("option", { name: "禁用" }));
  expect(onPreference).toHaveBeenCalledTimes(1);
  expect(onPreference).toHaveBeenCalledWith(
    runtime.tools.slice(0, 2).map((tool) => ({
      nativeToolName: tool.name,
      semanticFingerprint: fingerprint,
      permission: "disabled",
    })),
  );
  expect(screen.getByRole("button", { name: "只读工具 (2)" })).toHaveAttribute(
    "aria-expanded",
    "false",
  );
});
it("disables group updates while searching but permits a matching single-tool change", async () => {
  const onPreference = jest.fn();
  render(
    <PluginToolsPanel
      runtime={runtime}
      preferences={{
        ...preferences,
        tools: preferences.tools.map((item, index) => ({
          ...item,
          permission: index === 0 ? "allow" : "ask",
        })),
      }}
      onPreference={onPreference}
    />,
  );
  const search = screen.getByRole("searchbox");
  await userEvent.type(search, "  READ_A  ");
  expect(screen.getByRole("heading", { name: "管理权限 (1)" })).toBeVisible();
  expect(screen.getByRole("button", { name: "只读工具" })).toHaveAttribute(
    "aria-expanded",
    "true",
  );
  expect(group("只读工具")).toBeDisabled();
  expect(group("只读工具")).toHaveTextContent("允许");
  expect(
    screen.queryByRole("combobox", { name: "写入/删除工具整组权限" }),
  ).not.toBeInTheDocument();
  await userEvent.click(group("只读工具"));
  expect(onPreference).not.toHaveBeenCalled();
  await userEvent.click(
    within(permissions("read_a")).getByRole("button", { name: "禁用" }),
  );
  expect(onPreference).toHaveBeenCalledWith([
    {
      nativeToolName: "read_a",
      semanticFingerprint: fingerprint,
      permission: "disabled",
    },
  ]);
  await userEvent.clear(search);
  expect(group("只读工具")).toBeEnabled();
  expect(group("只读工具")).toHaveTextContent("混合");
  expect(screen.getByRole("button", { name: "只读工具 (2)" })).toHaveAttribute(
    "aria-expanded",
    "false",
  );
});
it("keeps a selected permission selected and defaults stale fingerprints to ask", async () => {
  render(
    <PluginToolsPanel
      runtime={runtime}
      preferences={{
        ...preferences,
        tools: preferences.tools.map((item) => ({
          ...item,
          semanticFingerprint: "stale",
          permission: "allow",
        })),
      }}
      onPreference={jest.fn()}
    />,
  );
  expect(group("只读工具")).toHaveTextContent("始终询问");
  await userEvent.click(screen.getByRole("button", { name: "只读工具 (2)" }));
  const ask = within(permissions("read_a")).getByRole("button", {
    name: "始终询问",
  });
  expect(ask).toHaveAttribute("aria-pressed", "true");
  await userEvent.click(ask);
  expect(ask).toHaveAttribute("aria-pressed", "true");
  expect(screen.getAllByText(/工具版本或风险已变化/u)).toHaveLength(2);
});
it("shows empty search and disables permission controls while busy", async () => {
  render(
    <PluginToolsPanel
      runtime={runtime}
      preferences={preferences}
      busy
      onPreference={jest.fn()}
    />,
  );
  expect(group("只读工具")).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "只读工具 (2)" }));
  expect(
    within(permissions("read_a")).getByRole("button", { name: "允许" }),
  ).toBeDisabled();
  await userEvent.type(screen.getByRole("searchbox"), "no match");
  expect(screen.getByText("没有匹配的工具。")).toBeVisible();
  expect(screen.queryByText(/允许仍受安全硬限制/u)).not.toBeInTheDocument();
});

it("group_count_and_arrow_follow_the_actual_open_state", async () => {
  render(
    <PluginToolsPanel
      runtime={runtime}
      preferences={preferences}
      onPreference={jest.fn()}
    />,
  );
  const folded = screen.getByRole("button", { name: "只读工具 (2)" });
  expect(folded.querySelector(".lucide-chevron-right")).not.toBeNull();
  await userEvent.click(folded);
  const expanded = screen.getByRole("button", { name: "只读工具" });
  expect(expanded).toHaveAttribute("aria-expanded", "true");
  expect(expanded.querySelector(".lucide-chevron-down")).not.toBeNull();
  expect(
    screen.queryByRole("button", { name: "只读工具 (2)" }),
  ).not.toBeInTheDocument();
  expect(screen.queryByText(/允许仍受安全硬限制/)).not.toBeInTheDocument();
});
