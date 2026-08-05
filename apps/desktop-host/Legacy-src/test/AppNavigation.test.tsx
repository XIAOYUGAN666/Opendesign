import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { AppNavigationProvider, useAppNavigation } from "../navigation/AppNavigation";

function Harness() {
  const nav = useAppNavigation();
  return (
    <div>
      <output aria-label="location">{JSON.stringify(nav.location)}</output>
      <output aria-label="history">
        {String(nav.canGoBack)}:{String(nav.canGoForward)}
      </output>
      <output aria-label="sidebar">{String(nav.sidebarOpen)}</output>
      <button type="button" onClick={() => nav.openPlugin("dlubal-rfem-mcp_server")}>
        plugin
      </button>
      <button type="button" onClick={() => nav.openChat()}>
        chat
      </button>
      <button type="button" onClick={nav.goBack}>
        back
      </button>
      <button type="button" onClick={nav.goForward}>
        forward
      </button>
      <button type="button" onClick={nav.toggleSidebar}>
        sidebar
      </button>
    </div>
  );
}

describe("AppNavigation", () => {
  it("tracks chat and plugin locations with back and forward history", async () => {
    const user = userEvent.setup();
    render(
      <AppNavigationProvider>
        <Harness />
      </AppNavigationProvider>,
    );

    expect(screen.getByLabelText("location")).toHaveTextContent(
      '{"surface":"chat"}',
    );
    expect(screen.getByLabelText("history")).toHaveTextContent("false:false");

    await user.click(screen.getByRole("button", { name: "plugin" }));
    expect(screen.getByLabelText("location")).toHaveTextContent(
      '{"surface":"plugins","pluginId":"dlubal-rfem-mcp_server"}',
    );
    expect(screen.getByLabelText("history")).toHaveTextContent("true:false");

    await user.click(screen.getByRole("button", { name: "chat" }));
    expect(screen.getByLabelText("location")).toHaveTextContent(
      '{"surface":"chat"}',
    );

    await user.click(screen.getByRole("button", { name: "back" }));
    expect(screen.getByLabelText("location")).toHaveTextContent(
      '{"surface":"plugins","pluginId":"dlubal-rfem-mcp_server"}',
    );
    expect(screen.getByLabelText("history")).toHaveTextContent("true:true");

    await user.click(screen.getByRole("button", { name: "back" }));
    expect(screen.getByLabelText("location")).toHaveTextContent(
      '{"surface":"chat"}',
    );
    expect(screen.getByLabelText("history")).toHaveTextContent("false:true");

    await user.click(screen.getByRole("button", { name: "forward" }));
    expect(screen.getByLabelText("location")).toHaveTextContent(
      '{"surface":"plugins","pluginId":"dlubal-rfem-mcp_server"}',
    );
  });

  it("does not add sidebar changes to navigation history", async () => {
    const user = userEvent.setup();
    render(
      <AppNavigationProvider>
        <Harness />
      </AppNavigationProvider>,
    );

    await user.click(screen.getByRole("button", { name: "sidebar" }));

    expect(screen.getByLabelText("sidebar")).toHaveTextContent("false");
    expect(screen.getByLabelText("history")).toHaveTextContent("false:false");
  });

  it("does not add repeated chat-surface navigation to history", async () => {
    const user = userEvent.setup();
    render(
      <AppNavigationProvider>
        <Harness />
      </AppNavigationProvider>,
    );

    await user.click(screen.getByRole("button", { name: "chat" }));

    expect(screen.getByLabelText("location")).toHaveTextContent(
      '{"surface":"chat"}',
    );
    expect(screen.getByLabelText("history")).toHaveTextContent("false:false");
  });
});
