import { render, screen } from "@testing-library/react";

import { PluginsPage } from "@/components/plugins/plugins-page";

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
  it("keeps the signed catalog visible without native or Agent runtime", async () => {
    render(<PluginsPage />);

    expect(
      await screen.findByRole("heading", { name: "Dlubal RFEM" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("请在桌面应用中使用安装、密钥与进程操作。"),
    ).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(8);
  });
});
