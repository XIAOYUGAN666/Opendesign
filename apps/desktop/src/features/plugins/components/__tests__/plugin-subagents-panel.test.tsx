import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { PluginSubagentsPanel } from "@/features/plugins/components/plugins/plugin-subagents-panel";
import type { PluginClient } from "@/features/plugins/client";

const summary = {
  name: "rhino-inspector",
  description: "Inspect Rhino.",
  enabled: true,
};

beforeAll(() => {
  if (!window.PointerEvent) {
    Object.defineProperty(window, "PointerEvent", {
      value: MouseEvent,
      configurable: true,
    });
  }
});

function renderPanel(packageEnabled: boolean) {
  const setSubagentEnabled = jest.fn().mockResolvedValue({
    packageId: "rhino",
    enabled: false,
    revision: 2,
  });
  const client = {
    listSubagents: jest.fn().mockResolvedValue({
      roles: [summary],
      packageEnabled,
      configurationVersion: 1,
    }),
    readSubagent: jest.fn().mockResolvedValue({
      ...summary,
      packageEnabled,
      configurationVersion: 1,
      instructions: "Inspect the viewport.",
      model: "inherit",
      reasoningEffort: null,
      tools: [{ server: "rhino", name: "get_context" }],
    }),
    setSubagentEnabled,
  } as unknown as PluginClient;
  render(
    <PluginSubagentsPanel
      client={client}
      packageId="rhino"
      packageEnabled={packageEnabled}
      revision={1}
      nativeRuntime
    />,
  );
  return setSubagentEnabled;
}

it("shares the saved preference between the detail and list and still opens a disabled role", async () => {
  const save = renderPanel(true);
  const open = await screen.findByRole("button", {
    name: "查看子智能体 rhino-inspector",
  });
  fireEvent.click(open);
  const dialog = await screen.findByRole("dialog");
  expect(
    await within(dialog).findByText("Inspect the viewport."),
  ).toBeVisible();
  expect(within(dialog).getByText("rhino/get_context")).toBeVisible();
  fireEvent.click(within(dialog).getByRole("switch"));
  await waitFor(() =>
    expect(within(dialog).getByRole("switch")).not.toBeChecked(),
  );
  expect(save).toHaveBeenCalledWith("rhino", "rhino-inspector", false);
  fireEvent.click(within(dialog).getByRole("button", { name: "Close" }));
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
  expect(screen.getByRole("switch")).not.toBeChecked();
  fireEvent.click(open);
  expect(await screen.findByText("Inspect the viewport.")).toBeVisible();
});

it("keeps role details readable while the parent plugin is disabled", async () => {
  const save = renderPanel(false);
  const open = await screen.findByRole("button", {
    name: "查看子智能体 rhino-inspector",
  });
  expect(screen.getByRole("switch")).toHaveAttribute("aria-disabled", "true");
  fireEvent.click(open);
  const dialog = await screen.findByRole("dialog");
  expect(
    await within(dialog).findByText("Inspect the viewport."),
  ).toBeVisible();
  const control = within(dialog).getByRole("switch");
  expect(control).toHaveAttribute("aria-disabled", "true");
  fireEvent.click(control);
  expect(save).not.toHaveBeenCalled();
});
