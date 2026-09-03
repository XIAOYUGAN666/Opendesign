const tauriWindow = {
  minimize: jest.fn(async () => undefined),
  toggleMaximize: jest.fn(async () => undefined),
  close: jest.fn(async () => undefined),
  isMaximized: jest.fn(async () => false),
  onResized: jest.fn(async () => () => undefined),
};

jest.mock("@tauri-apps/api/window", () => ({
  getCurrentWindow: jest.fn(() => tauriWindow),
}));

import { createWindowControls } from "@/components/app/window-controls";

describe("window controls adapter", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    Object.defineProperty(window, "__TAURI_INTERNALS__", {
      configurable: true,
      value: {},
    });
  });

  test("uses the Tauri window API only when the host exposes Tauri internals", async () => {
    const controls = createWindowControls();
    tauriWindow.isMaximized.mockResolvedValueOnce(true);

    await controls.minimize();
    expect(await controls.toggleMaximize()).toBe(true);
    await controls.close();

    expect(tauriWindow.minimize).toHaveBeenCalledTimes(1);
    expect(tauriWindow.toggleMaximize).toHaveBeenCalledTimes(1);
    expect(tauriWindow.close).toHaveBeenCalledTimes(1);
  });

  test("is a safe browser no-op and never claims maximized", async () => {
    Object.defineProperty(window, "__TAURI_INTERNALS__", {
      configurable: true,
      value: undefined,
    });
    const controls = createWindowControls();
    const listener = jest.fn();

    expect(await controls.isMaximized()).toBe(false);
    expect(await controls.toggleMaximize()).toBe(false);
    await controls.minimize();
    await controls.close();
    const unsubscribe = controls.subscribeMaximized(listener);
    unsubscribe();

    expect(listener).not.toHaveBeenCalled();
    expect(tauriWindow.minimize).not.toHaveBeenCalled();
    expect(tauriWindow.toggleMaximize).not.toHaveBeenCalled();
    expect(tauriWindow.close).not.toHaveBeenCalled();
  });
});
