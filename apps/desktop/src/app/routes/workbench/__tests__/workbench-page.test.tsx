import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.unmock("react-resizable-panels");

import { WorkbenchPage } from "@/app/routes/workbench/workbench-page";
import { WorkbenchRoute } from "@/app/routes/workbench/workbench-route";
import {
  isArtifactPaneInitiallyOpen,
  WORKBENCH_NARROW_MEDIA_QUERY,
} from "@/app/routes/workbench/workbench-responsive-state";

function installMatchMedia(matches: boolean) {
  let narrowMatches = matches;
  const narrowListeners = new Set<(event: MediaQueryListEvent) => void>();
  const matchMedia = vi.fn().mockImplementation((query: string) => {
    const isNarrowQuery = query === WORKBENCH_NARROW_MEDIA_QUERY;
    return {
      addEventListener: (
        type: string,
        listener: (event: MediaQueryListEvent) => void,
      ) => {
        if (isNarrowQuery && type === "change") {
          narrowListeners.add(listener);
        }
      },
      dispatchEvent: vi.fn(),
      get matches() {
        return isNarrowQuery ? narrowMatches : false;
      },
      media: query,
      onchange: null,
      removeEventListener: (
        type: string,
        listener: (event: MediaQueryListEvent) => void,
      ) => {
        if (isNarrowQuery && type === "change") {
          narrowListeners.delete(listener);
        }
      },
    };
  });

  Object.defineProperty(window, "matchMedia", {
    configurable: true,
    value: matchMedia,
  });

  return {
    matchMedia,
    setNarrowMatches(nextMatches: boolean) {
      narrowMatches = nextMatches;
      const event = {
        matches: nextMatches,
        media: WORKBENCH_NARROW_MEDIA_QUERY,
      } as MediaQueryListEvent;
      narrowListeners.forEach((listener) => listener(event));
    },
  };
}

function renderWorkbench() {
  return render(
    <WorkbenchPage conversation={<div aria-label="临时对话区域">会话</div>} />,
  );
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Workbench responsive state", () => {
  it("falls back to the desktop-open state when matchMedia is unavailable", () => {
    Object.defineProperty(window, "matchMedia", {
      configurable: true,
      value: undefined,
    });

    expect(isArtifactPaneInitiallyOpen()).toBe(true);
  });

  it("uses the single 1199px media query only for the initial pane choice", () => {
    const matchMedia = vi.fn().mockReturnValue({ matches: true });

    expect(isArtifactPaneInitiallyOpen(matchMedia)).toBe(false);
    expect(matchMedia).toHaveBeenCalledWith(WORKBENCH_NARROW_MEDIA_QUERY);
  });
});

describe("WorkbenchPage", () => {
  it("receives the temporary unavailable conversation slot from the route", () => {
    installMatchMedia(true);

    render(<WorkbenchRoute />);

    expect(screen.getByRole("region", { name: "当前对话" })).toHaveTextContent(
      "对话将在 Agent Server 就绪后显示",
    );
  });

  it("shows the fallback title and starts with the pane open at 1440px", () => {
    installMatchMedia(false);

    renderWorkbench();

    expect(screen.getByRole("heading", { name: "新对话" })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "关闭产物区域" }),
    ).toBeInTheDocument();
  });

  it("toggles the open pane from the Workbench header", async () => {
    const user = userEvent.setup();
    installMatchMedia(false);

    renderWorkbench();

    await user.click(screen.getByRole("button", { name: "收起产物区域" }));
    expect(
      screen.queryByRole("complementary", { name: "产物区域" }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "打开产物区域" }),
    ).toBeInTheDocument();
  });

  it("starts closed at 1024px and does not override an explicit user choice", async () => {
    const user = userEvent.setup();
    const mediaQuery = installMatchMedia(true);

    renderWorkbench();

    expect(
      screen.queryByRole("complementary", { name: "产物区域" }),
    ).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "打开产物区域" }));
    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();

    act(() => mediaQuery.setNarrowMatches(false));
    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
  });

  it("opens the compact pane as an overlay without putting it in the conversation flow", async () => {
    const user = userEvent.setup();
    installMatchMedia(true);

    renderWorkbench();
    await user.click(screen.getByRole("button", { name: "打开产物区域" }));

    expect(screen.getByTestId("conversation")).toHaveAttribute(
      "data-min-size",
      "560px",
    );
    expect(screen.getByTestId("artifact-overlay")).toHaveAttribute(
      "data-layout",
      "overlay",
    );
    expect(screen.getByTestId("artifact-overlay")).toHaveClass("absolute");
    expect(screen.getByTestId("artifacts")).toHaveAttribute(
      "data-min-size",
      "280px",
    );
    expect(screen.getByTestId("artifacts")).toHaveAttribute(
      "data-max-size",
      "560px",
    );
    expect(
      screen.getByRole("separator", { name: "调整产物区域宽度" }),
    ).toHaveClass("w-2");
  });

  it("preserves an open compact pane when switching back to the desktop split", async () => {
    const user = userEvent.setup();
    const mediaQuery = installMatchMedia(true);

    renderWorkbench();
    await user.click(screen.getByRole("button", { name: "打开产物区域" }));
    expect(screen.getByTestId("artifact-overlay")).toBeInTheDocument();

    act(() => mediaQuery.setNarrowMatches(false));

    expect(screen.queryByTestId("artifact-overlay")).not.toBeInTheDocument();
    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("workbench-split")).toBeInTheDocument();
  });

  it("exposes pixel constraints and an accessible 8px separator with a visible rule", () => {
    installMatchMedia(false);

    renderWorkbench();

    const center = screen.getByTestId("conversation");
    const artifacts = screen.getByTestId("artifacts");
    const separator = screen.getByRole("separator", {
      name: "调整产物区域宽度",
    });

    expect(center).toHaveAttribute("data-min-size", "560px");
    expect(artifacts).toHaveAttribute("data-min-size", "280px");
    expect(artifacts).toHaveAttribute("data-max-size", "560px");
    expect(separator).toHaveClass("w-2");
    expect(separator.querySelector("[data-slot='separator-rule']")).toHaveClass(
      "w-px",
    );
  });

  it("supports keyboard resizing and remembers the latest width until unmount", async () => {
    const user = userEvent.setup();
    installMatchMedia(false);

    renderWorkbench();

    const separator = screen.getByRole("separator", {
      name: "调整产物区域宽度",
    });
    const before = separator.getAttribute("aria-valuenow");
    fireEvent.keyDown(separator, { key: "ArrowLeft" });
    fireEvent.keyUp(separator, { key: "ArrowLeft" });
    const resized = separator.getAttribute("aria-valuenow");

    expect(resized).not.toBe(before);

    await user.click(screen.getByRole("button", { name: "关闭产物区域" }));
    await user.click(screen.getByRole("button", { name: "打开产物区域" }));

    expect(
      screen
        .getByRole("separator", { name: "调整产物区域宽度" })
        .getAttribute("aria-valuenow"),
    ).toBe(resized);
  });

  it("supports keyboard resizing and reopening in the compact overlay", async () => {
    const user = userEvent.setup();
    installMatchMedia(true);

    renderWorkbench();
    await user.click(screen.getByRole("button", { name: "打开产物区域" }));

    const separator = screen.getByRole("separator", {
      name: "调整产物区域宽度",
    });
    const before = separator.getAttribute("aria-valuenow");
    fireEvent.keyDown(separator, { key: "ArrowLeft" });
    fireEvent.keyUp(separator, { key: "ArrowLeft" });
    const resized = separator.getAttribute("aria-valuenow");

    expect(resized).not.toBe(before);

    await user.click(screen.getByRole("button", { name: "关闭产物区域" }));
    await user.click(screen.getByRole("button", { name: "打开产物区域" }));

    expect(
      screen.getByRole("separator", { name: "调整产物区域宽度" }),
    ).toHaveAttribute("aria-valuenow");
    expect(
      screen.getByRole("complementary", { name: "产物区域" }),
    ).toBeInTheDocument();
  });

  it("does not read or write localStorage across a remount", () => {
    installMatchMedia(false);
    const getItem = vi.spyOn(Storage.prototype, "getItem");
    const setItem = vi.spyOn(Storage.prototype, "setItem");

    const first = renderWorkbench();
    first.unmount();
    renderWorkbench();

    expect(getItem).not.toHaveBeenCalled();
    expect(setItem).not.toHaveBeenCalled();
  });
});
