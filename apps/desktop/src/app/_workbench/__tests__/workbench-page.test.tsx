jest.unmock("react-resizable-panels");

import {
  isArtifactPaneInitiallyOpen,
  WORKBENCH_NARROW_MEDIA_QUERY,
} from "@/app/_workbench/workbench-responsive-state";
import { WorkbenchPage } from "@/app/_workbench/workbench-page";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

function renderWorkbench({
  compactLayout = false,
  initialArtifactPaneOpen = true,
}: {
  compactLayout?: boolean;
  initialArtifactPaneOpen?: boolean;
} = {}) {
  return render(
    <WorkbenchPage
      chat={<div>Chat content</div>}
      compactLayout={compactLayout}
      initialArtifactPaneOpen={initialArtifactPaneOpen}
    />,
  );
}

describe("Workbench responsive state", () => {
  it("falls back safely when matchMedia is unavailable", () => {
    const originalMatchMedia = window.matchMedia;
    Object.defineProperty(window, "matchMedia", {
      configurable: true,
      value: undefined,
    });

    expect(isArtifactPaneInitiallyOpen()).toBe(true);

    Object.defineProperty(window, "matchMedia", {
      configurable: true,
      value: originalMatchMedia,
    });
  });

  it("uses the 1199px media query for the initial pane choice", () => {
    const matchMedia = jest.fn().mockReturnValue({ matches: true });
    expect(isArtifactPaneInitiallyOpen(matchMedia)).toBe(false);
    expect(matchMedia).toHaveBeenCalledWith(WORKBENCH_NARROW_MEDIA_QUERY);
  });
});

describe("WorkbenchPage", () => {
  it("renders the Chat region and desktop Artifact pane", () => {
    renderWorkbench();

    expect(screen.getByRole("heading", { name: "Chat" })).toBeVisible();
    expect(screen.getByRole("region", { name: "Chat" })).toHaveTextContent(
      "Chat content",
    );
    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("chat")).toHaveAttribute(
      "data-min-size",
      "560px",
    );
  });

  it("closes and reopens the desktop Artifact pane", async () => {
    const user = userEvent.setup();
    renderWorkbench();

    await user.click(screen.getByRole("button", { name: "收起产物区域" }));
    expect(
      screen.queryByRole("complementary", { name: "产物区域" }),
    ).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "打开产物区域" }));
    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
  });

  it("opens compact Artifact content as an overlay outside Chat flow", async () => {
    const user = userEvent.setup();
    renderWorkbench({ compactLayout: true, initialArtifactPaneOpen: false });

    await user.click(screen.getByRole("button", { name: "打开产物区域" }));

    expect(screen.getByTestId("artifact-overlay")).toHaveAttribute(
      "data-layout",
      "overlay",
    );
    expect(screen.getByTestId("artifact-overlay")).toHaveClass("absolute");
    expect(screen.getByTestId("chat")).toHaveTextContent("Chat content");
  });

  it("supports keyboard resizing and remembers width across close/reopen", async () => {
    const user = userEvent.setup();
    renderWorkbench();
    const separator = screen.getByRole("separator", {
      name: "调整产物区域宽度",
    });
    const before = separator.getAttribute("aria-valuenow");

    fireEvent.keyDown(separator, { key: "ArrowLeft" });
    fireEvent.keyUp(separator, { key: "ArrowLeft" });
    expect(separator.getAttribute("aria-valuenow")).not.toBe(before);

    await user.click(screen.getByRole("button", { name: "收起产物区域" }));
    const rememberedWidth = screen
      .getByTestId("artifacts")
      .getAttribute("data-remembered-width");
    await user.click(screen.getByRole("button", { name: "打开产物区域" }));
    expect(screen.getByTestId("artifacts")).toHaveAttribute(
      "data-remembered-width",
      rememberedWidth,
    );
  });

  it("does not use localStorage for pane state", () => {
    const getItem = jest.spyOn(Storage.prototype, "getItem");
    const setItem = jest.spyOn(Storage.prototype, "setItem");
    const view = renderWorkbench();
    view.unmount();
    renderWorkbench();

    expect(getItem).not.toHaveBeenCalled();
    expect(setItem).not.toHaveBeenCalled();
  });
});
