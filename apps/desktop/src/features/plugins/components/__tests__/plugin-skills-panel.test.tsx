import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PluginSkillsPanel } from "@/features/plugins/components/plugins/plugin-skills-panel";
import { browserPluginCatalog } from "@/features/plugins/browser-fixture";
import type { PluginClient } from "@/features/plugins/client";

beforeAll(() => {
  if (!window.PointerEvent)
    Object.defineProperty(window, "PointerEvent", {
      configurable: true,
      value: MouseEvent,
    });
});

it("lists signed skills, previews markdown and changes only the selected switch", async () => {
  const skillId = "plugin-cd434894d3772ed6--workflow";
  const plugin = {
    ...browserPluginCatalog[0],
    installationState: "installed" as const,
    enabled: true,
    revision: 4,
  };
  const listSkills = jest.fn(async () => ({
    packageId: plugin.packageId,
    revision: 4,
    skills: [
      { skillId, title: "workflow", description: "A workflow", enabled: true },
    ],
  }));
  const readSkill = jest.fn(async () => ({
    packageId: plugin.packageId,
    skillId,
    revision: 4,
    markdown:
      "---\nname: workflow\ndescription: A workflow\n---\n# Workflow\n\nInstructions",
  }));
  const setSkillEnabled = jest.fn(async () => plugin);
  const client = {
    listSkills,
    readSkill,
    setSkillEnabled,
  } as unknown as PluginClient;
  render(
    <PluginSkillsPanel
      plugin={plugin}
      client={client}
      nativeRuntime
      onRefresh={async () => {}}
    />,
  );
  expect(await screen.findByText("workflow")).toBeVisible();
  expect(screen.queryByText(skillId)).not.toBeInTheDocument();
  expect(screen.getByText("技能 (1)")).toBeVisible();
  await userEvent.click(
    screen.getByRole("button", { name: "查看技能 workflow" }),
  );
  expect(
    await screen.findByRole("dialog", { name: "workflow" }),
  ).toHaveTextContent("Instructions");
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
        skillId,
        enabled: false,
        expectedRevision: 4,
      }),
    ),
  );
  expect(readSkill).toHaveBeenCalledTimes(1);
  expect(readSkill).toHaveBeenCalledWith(expect.objectContaining({ skillId }));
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
  } as unknown as PluginClient;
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

it("omits an empty skill section and keeps the saved skill choice visible while the package is disabled", async () => {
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
  const client = { listSkills } as unknown as PluginClient;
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
  expect(
    screen.getByRole("list", { name: /原有开关状态会保留/u }),
  ).toBeVisible();
  view.rerender(
    <PluginSkillsPanel
      key="next"
      plugin={{ ...plugin, enabled: true, revision: 5 }}
      client={client}
      nativeRuntime
    />,
  );
  expect(toggle).toBeChecked();
});

it("keeps the skill row and its preview mounted while a plugin preference refreshes", async () => {
  const plugin = {
    ...browserPluginCatalog[0],
    installationState: "installed" as const,
    enabled: true,
    revision: 4,
  };
  const snapshot = {
    packageId: plugin.packageId,
    revision: 4,
    skills: [{ skillId: "workflow", description: "Fixture", enabled: true }],
  };
  const listSkills = jest.fn().mockResolvedValueOnce(snapshot);
  let completeRefresh!: (value: typeof snapshot) => void;
  listSkills.mockImplementationOnce(
    () =>
      new Promise((resolve) => {
        completeRefresh = resolve;
      }),
  );
  const client = {
    listSkills,
    readSkill: jest.fn().mockResolvedValue({ markdown: "# Instructions" }),
  } as unknown as PluginClient;
  const view = render(
    <PluginSkillsPanel plugin={plugin} client={client} nativeRuntime />,
  );
  const row = await screen.findByRole("button", { name: "查看技能 workflow" });
  await userEvent.click(row);
  const preview = await screen.findByRole("dialog", { name: "workflow" });
  await screen.findByText("Instructions");
  view.rerender(
    <PluginSkillsPanel
      plugin={{ ...plugin, enabled: false, revision: 5 }}
      client={client}
      nativeRuntime
    />,
  );
  expect(screen.getByRole("dialog", { name: "workflow" })).toBe(preview);
  expect(row).toBeInTheDocument();
  await act(async () => completeRefresh({ ...snapshot, revision: 5 }));
  expect(row).toBeInTheDocument();
  expect(preview).toHaveTextContent("Instructions");
  await userEvent.keyboard("{Escape}");
  expect(screen.getByRole("button", { name: "查看技能 workflow" })).toBe(row);
});
