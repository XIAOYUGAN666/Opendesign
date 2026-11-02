import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginSkillsPanel } from "@/components/plugins/plugins/plugin-skills-panel";
import { browserPluginCatalog } from "@/lib/plugins/browser-fixture";
import type { PluginHostClient } from "@/lib/plugins/client";

beforeAll(() => {
  if (!window.PointerEvent)
    Object.defineProperty(window, "PointerEvent", {
      configurable: true,
      value: MouseEvent,
    });
});

it("lists signed skills, previews markdown and changes only the selected switch", async () => {
  const plugin = {
    ...browserPluginCatalog[0],
    installationState: "installed" as const,
    enabled: true,
    revision: 4,
  };
  const listSkills = jest.fn(async () => ({
    packageId: plugin.packageId,
    revision: 4,
    skills: [{ skillId: "workflow", description: "A workflow", enabled: true }],
  }));
  const readSkill = jest.fn(async () => ({
    packageId: plugin.packageId,
    skillId: "workflow",
    revision: 4,
    markdown:
      "---\nname: workflow\ndescription: A workflow\n---\n# Workflow\n\nInstructions",
  }));
  const setSkillEnabled = jest.fn(async () => plugin);
  const client = {
    listSkills,
    readSkill,
    setSkillEnabled,
  } as unknown as PluginHostClient;
  render(
    <PluginSkillsPanel
      plugin={plugin}
      client={client}
      nativeRuntime
      onRefresh={async () => {}}
    />,
  );
  expect(await screen.findByText("workflow")).toBeVisible();
  expect(screen.getByText("技能 (1)")).toBeVisible();
  await userEvent.click(
    screen.getByRole("button", { name: "查看技能 workflow" }),
  );
  expect(await screen.findByRole("dialog")).toHaveTextContent("Instructions");
  expect(screen.getByRole("dialog")).toHaveTextContent("A workflow");
  expect(screen.getByRole("dialog")).not.toHaveTextContent("name: workflow");
  expect(screen.getByRole("dialog")).toContainElement(
    screen.getByRole("switch", { name: "启用技能 workflow" }),
  );
  await userEvent.keyboard("{Escape}");
  await userEvent.click(
    screen.getByRole("switch", { name: "启用技能 workflow" }),
  );
  await waitFor(() =>
    expect(setSkillEnabled).toHaveBeenCalledWith(
      expect.objectContaining({
        skillId: "workflow",
        enabled: false,
        expectedRevision: 4,
      }),
    ),
  );
  expect(readSkill).toHaveBeenCalledTimes(1);
});

it("ignores an old preview response after closing and reopening the same skill", async () => {
  const plugin = {
    ...browserPluginCatalog[0],
    installationState: "installed" as const,
    enabled: true,
    revision: 4,
  };
  let resolve!: (value: {
    packageId: string;
    skillId: string;
    revision: number;
    markdown: string;
  }) => void;
  const reply = new Promise<{
    packageId: string;
    skillId: string;
    revision: number;
    markdown: string;
  }>((done) => {
    resolve = done;
  });
  const client = {
    listSkills: jest.fn(async () => ({
      packageId: plugin.packageId,
      revision: 4,
      skills: [{ skillId: "workflow", description: "Fixture", enabled: true }],
    })),
    readSkill: jest.fn().mockReturnValueOnce(reply).mockResolvedValueOnce({
      packageId: plugin.packageId,
      skillId: "workflow",
      revision: 4,
      markdown: "# Current response",
    }),
  } as unknown as PluginHostClient;
  render(<PluginSkillsPanel plugin={plugin} client={client} nativeRuntime />);
  await userEvent.click(
    await screen.findByRole("button", { name: "查看技能 workflow" }),
  );
  await userEvent.keyboard("{Escape}");
  await userEvent.click(
    screen.getByRole("button", { name: "查看技能 workflow" }),
  );
  expect(await screen.findByText("Current response")).toBeVisible();
  await act(async () =>
    resolve({
      packageId: plugin.packageId,
      skillId: "workflow",
      revision: 4,
      markdown: "# Late response",
    }),
  );
  expect(screen.getByRole("dialog")).not.toHaveTextContent("Late response");
});

it("omits an empty skill section and preserves the visible choice when a package is disabled", async () => {
  const plugin = {
    ...browserPluginCatalog[0],
    installationState: "installed" as const,
    enabled: false,
    revision: 4,
  };
  const listSkills = jest.fn(async () => ({
    packageId: plugin.packageId,
    revision: 4,
    skills: [] as { skillId: string; description: string; enabled: boolean }[],
  }));
  const client = { listSkills } as unknown as PluginHostClient;
  const view = render(
    <PluginSkillsPanel plugin={plugin} client={client} nativeRuntime />,
  );
  await waitFor(() => expect(listSkills).toHaveBeenCalled());
  await waitFor(() =>
    expect(
      screen.queryByRole("region", { name: "技能" }),
    ).not.toBeInTheDocument(),
  );
  listSkills.mockResolvedValueOnce({
    packageId: plugin.packageId,
    revision: 5,
    skills: [{ skillId: "workflow", description: "Fixture", enabled: true }],
  });
  view.rerender(
    <PluginSkillsPanel
      key="next"
      plugin={{ ...plugin, revision: 5 }}
      client={client}
      nativeRuntime
    />,
  );
  const toggle = await screen.findByRole("switch", {
    name: "启用技能 workflow",
  });
  expect(toggle).toBeChecked();
  expect(toggle).toHaveAttribute("aria-disabled", "true");
  expect(screen.getByText(/原有开关状态会保留/u)).toBeVisible();
});
