import { createAgentServerControlPlane } from "@/app/_bootstrap/control-plane-selection";
import { DesktopClientRoot } from "@/app/_bootstrap/desktop-client-root";
import { render, screen } from "@testing-library/react";
import { act } from "react";

jest.mock("@/app/_bootstrap/control-plane-selection", () => ({
  createAgentServerControlPlane: jest.fn(),
}));

jest.mock("@/app/_providers/app-providers", () => ({
  AppProviders: ({ children }: React.PropsWithChildren) => (
    <div data-testid="app-providers">{children}</div>
  ),
}));

jest.mock("@/app/_shell/app-shell", () => ({
  AppShell: ({ children }: React.PropsWithChildren) => (
    <div data-testid="app-shell">{children}</div>
  ),
}));

jest.mock("@/components/ui/tooltip", () => ({
  TooltipProvider: ({ children }: React.PropsWithChildren) => <>{children}</>,
}));

const mockCreateAgentServerControlPlane = jest.mocked(
  createAgentServerControlPlane,
);

describe("DesktopClientRoot", () => {
  it("selects the control plane after hydration before mounting page children", async () => {
    const originalEnabled = process.env.NEXT_PUBLIC_OPENDESIGN_E2E;
    const originalUrl = process.env.NEXT_PUBLIC_OPENDESIGN_E2E_AGENT_SERVER_URL;
    process.env.NEXT_PUBLIC_OPENDESIGN_E2E = "1";
    process.env.NEXT_PUBLIC_OPENDESIGN_E2E_AGENT_SERVER_URL =
      "http://127.0.0.1:8123";

    let resolveControlPlane!: (value: never) => void;
    mockCreateAgentServerControlPlane.mockReturnValue(
      new Promise((resolve) => {
        resolveControlPlane = resolve;
      }),
    );

    render(
      <DesktopClientRoot>
        <div>Page child</div>
      </DesktopClientRoot>,
    );

    expect(screen.getByRole("status")).toHaveTextContent("正在初始化桌面连接…");
    expect(screen.queryByText("Page child")).not.toBeInTheDocument();
    expect(mockCreateAgentServerControlPlane).toHaveBeenCalledWith({
      e2eEnabled: "1",
      e2eAgentServerUrl: "http://127.0.0.1:8123",
    });

    await act(async () => {
      resolveControlPlane({} as never);
    });

    expect(screen.getByTestId("app-providers")).toBeInTheDocument();
    expect(screen.getByTestId("app-shell")).toHaveTextContent("Page child");

    process.env.NEXT_PUBLIC_OPENDESIGN_E2E = originalEnabled;
    process.env.NEXT_PUBLIC_OPENDESIGN_E2E_AGENT_SERVER_URL = originalUrl;
  });
});
