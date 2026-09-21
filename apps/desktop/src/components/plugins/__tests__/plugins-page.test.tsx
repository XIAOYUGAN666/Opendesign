import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { PluginsPage } from "@/components/plugins/plugins-page";

const mockPush = jest.fn();
let mockSearchParams = new URLSearchParams("package=rhino");

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: mockPush }),
  useSearchParams: () => mockSearchParams,
}));

jest.mock("@/components/MyAssistant", () => ({
  useAgentServerRuntime: () => ({
    state: { phase: "failed", error: { category: "serverExited" } },
  }),
}));

jest.mock("@tauri-apps/api/core", () => ({
  isTauri: () => false,
  invoke: jest.fn(),
}));

jest.mock("@tauri-apps/api/event", () => ({
  listen: jest.fn(async () => () => undefined),
}));

describe("PluginsPage", () => {
  beforeEach(() => {
    mockPush.mockReset();
    mockSearchParams = new URLSearchParams("package=rhino");
  });

  it("shows both package cards and restores the selected package from the URL", async () => {
    render(<PluginsPage />);

    const rfem = await screen.findByRole("button", { name: /Dlubal RFEM/u });
    const rhino = screen.getByRole("button", { name: /^Rhino/u });

    expect(rfem).toBeInTheDocument();
    expect(rhino).toHaveAttribute("aria-current", "page");
    expect(
      screen.getByRole("heading", { level: 2, name: "Rhino" }),
    ).toBeInTheDocument();
  });

  it("updates the URL selection with keyboard activation", async () => {
    const user = userEvent.setup();
    render(<PluginsPage />);

    const rfem = await screen.findByRole("button", { name: /Dlubal RFEM/u });
    rfem.focus();
    await user.keyboard("{Enter}");

    await waitFor(() =>
      expect(mockPush).toHaveBeenCalledWith("/plugins?package=dlubal-rfem", {
        scroll: false,
      }),
    );
  });
});
