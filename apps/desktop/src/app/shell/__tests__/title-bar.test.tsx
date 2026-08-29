import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

import { TitleBar } from "@/app/shell/title-bar";

const windowApi = vi.hoisted(() => ({
  minimize: vi.fn(async () => undefined),
  maximize: vi.fn(async () => undefined),
  toggleMaximize: vi.fn(async () => undefined),
  close: vi.fn(async () => undefined),
}));
const getCurrentWindow = vi.hoisted(() => vi.fn(() => windowApi));

vi.mock("@tauri-apps/api/window", () => ({ getCurrentWindow }));

describe("TitleBar", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  test("does not touch the native window before a user requests a control", () => {
    render(<TitleBar />);

    expect(getCurrentWindow).not.toHaveBeenCalled();
    expect(windowApi.minimize).not.toHaveBeenCalled();
    expect(windowApi.maximize).not.toHaveBeenCalled();
    expect(windowApi.toggleMaximize).not.toHaveBeenCalled();
    expect(windowApi.close).not.toHaveBeenCalled();
  });

  test("delegates window controls only through the narrow current-window API", async () => {
    const user = userEvent.setup();
    render(<TitleBar />);

    await user.click(screen.getByRole("button", { name: "最小化窗口" }));
    await user.click(screen.getByRole("button", { name: "切换窗口最大化" }));
    await user.click(screen.getByRole("button", { name: "关闭窗口" }));

    expect(getCurrentWindow).toHaveBeenCalledTimes(3);
    expect(windowApi.minimize).toHaveBeenCalledOnce();
    expect(windowApi.maximize).not.toHaveBeenCalled();
    expect(windowApi.toggleMaximize).toHaveBeenCalledOnce();
    expect(windowApi.close).toHaveBeenCalledOnce();
  });
});
