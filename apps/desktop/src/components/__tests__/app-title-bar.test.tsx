import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { TitleBar } from "@/components/app-title-bar";

const windowControls = {
  minimize: jest.fn(async () => undefined),
  toggleMaximize: jest.fn(async () => false),
  close: jest.fn(async () => undefined),
  isMaximized: jest.fn(async () => false),
  subscribeMaximized: jest.fn(() => () => undefined),
  showSystemMenu: jest.fn(async () => undefined),
};

jest.mock("@/lib/desktop/window", () => ({
  createWindowControls: () => windowControls,
}));

jest.mock("@/components/mode-toggle", () => ({
  ModeToggle: () => <button aria-label="切换主题" type="button" />,
}));

describe("TitleBar", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    windowControls.toggleMaximize
      .mockResolvedValueOnce(true)
      .mockResolvedValueOnce(false);
  });

  test("places the theme control before native window controls", () => {
    render(<TitleBar />);

    const labels = ["切换主题", "最小化窗口", "最大化窗口", "关闭窗口"].map(
      (name) => screen.getByRole("button", { name }),
    );

    expect(
      labels.every((element, index) => {
        const next = labels[index + 1];
        return (
          !next ||
          Boolean(
            element.compareDocumentPosition(next) &
            Node.DOCUMENT_POSITION_FOLLOWING,
          )
        );
      }),
    ).toBe(true);
  });

  test("uses the shared window titlebar height mapped to the 40px foundation space", () => {
    render(<TitleBar />);
    expect(screen.getByRole("banner", { name: "窗口标题栏" })).toHaveClass(
      "h-[var(--window-titlebar-height)]",
    );
    const globals = readFileSync(
      join(process.cwd(), "src/app/globals.css"),
      "utf8",
    );
    const foundations = readFileSync(
      join(process.cwd(), "src/styles/foundations.generated.css"),
      "utf8",
    );
    expect(globals).toMatch(
      /--window-titlebar-height:\s*var\(--ds-space-500\)/,
    );
    expect(foundations.match(/--ds-space-500:\s*([^;]+)/)?.[1]).toBe("2.5rem");
  });

  test("delegates window controls only through the narrow current-window API", async () => {
    const user = userEvent.setup();
    render(<TitleBar />);

    await user.click(screen.getByRole("button", { name: "最小化窗口" }));
    await user.click(screen.getByRole("button", { name: "最大化窗口" }));
    expect(
      screen
        .getByRole("button", { name: "还原窗口" })
        .querySelector("svg.lucide-copy"),
    ).toHaveAttribute("aria-hidden", "true");
    await user.click(screen.getByRole("button", { name: "还原窗口" }));
    await user.click(screen.getByRole("button", { name: "关闭窗口" }));

    expect(windowControls.minimize).toHaveBeenCalledTimes(1);
    expect(windowControls.toggleMaximize).toHaveBeenCalledTimes(2);
    expect(windowControls.close).toHaveBeenCalledTimes(1);
  });

  test("opens the Windows system menu from the caption, not its controls", () => {
    render(<TitleBar />);
    fireEvent.contextMenu(screen.getByText("OpenDesign"));
    fireEvent.contextMenu(screen.getByRole("button", { name: "关闭窗口" }));
    expect(windowControls.showSystemMenu).toHaveBeenCalledTimes(1);
  });
});
