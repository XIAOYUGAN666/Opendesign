import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { TitleBar } from "@/app/_shell/title-bar";

const windowControls = {
  minimize: jest.fn(async () => undefined),
  toggleMaximize: jest.fn(async () => false),
  close: jest.fn(async () => undefined),
  isMaximized: jest.fn(async () => false),
  subscribeMaximized: jest.fn(() => () => undefined),
};

jest.mock("@/app/_shell/window-controls", () => ({
  createWindowControls: () => windowControls,
}));

describe("TitleBar", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    windowControls.toggleMaximize
      .mockResolvedValueOnce(true)
      .mockResolvedValueOnce(false);
  });

  test("does not touch the native window before a user requests a control", () => {
    render(<TitleBar />);

    expect(screen.getByLabelText("窗口标题栏")).toHaveClass("h-10");
    expect(screen.getAllByText("OpenDesign")).toHaveLength(1);
    for (const [name, iconClass] of [
      ["最小化窗口", "lucide-minus"],
      ["最大化窗口", "lucide-square"],
      ["关闭窗口", "lucide-x"],
    ] as const) {
      const icon = screen
        .getByRole("button", { name })
        .querySelector(`svg.${iconClass}`);
      expect(icon).toHaveAttribute("aria-hidden", "true");
    }

    expect(windowControls.minimize).not.toHaveBeenCalled();
    expect(windowControls.toggleMaximize).not.toHaveBeenCalled();
    expect(windowControls.close).not.toHaveBeenCalled();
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
});
