import { useDesktopBootstrap } from "@/app/_bootstrap/desktop-bootstrap-context";
import { WorkbenchRoute } from "@/app/_workbench/workbench-route";
import { fireEvent, render, screen } from "@testing-library/react";

jest.mock("@/app/_bootstrap/desktop-bootstrap-context", () => ({
  useDesktopBootstrap: jest.fn(),
}));

jest.mock("@/features/chat/MyAssistant", () => ({
  MyAssistant: ({
    apiUrl,
    assistantId,
  }: {
    apiUrl: string;
    assistantId: string;
  }) => (
    <div
      data-api-url={apiUrl}
      data-assistant-id={assistantId}
      data-testid="my-assistant"
    />
  ),
}));

const mockUseDesktopBootstrap = jest.mocked(useDesktopBootstrap);
const retry = jest.fn(() => Promise.resolve());

describe("WorkbenchRoute", () => {
  beforeEach(() => {
    retry.mockClear();
  });

  it.each([
    ["booting", "正在初始化桌面连接…"],
    ["startingAgentServer", "正在启动 Agent Server…"],
    ["waitingForReadiness", "正在等待 Agent Server 就绪…"],
  ] as const)("renders the %s bootstrap state", (phase, message) => {
    mockUseDesktopBootstrap.mockReturnValue({ state: { phase }, retry });

    render(<WorkbenchRoute />);

    expect(screen.getByRole("status")).toHaveTextContent(message);
    expect(screen.getByRole("region", { name: "Chat" })).toBeInTheDocument();
  });

  it("passes the validated Tauri connection to MyAssistant", () => {
    mockUseDesktopBootstrap.mockReturnValue({
      state: {
        phase: "ready",
        connection: {
          agentServerUrl: "http://127.0.0.1:8123",
          assistantId: "agent",
        },
      },
      retry,
    });

    render(<WorkbenchRoute />);

    expect(screen.getByTestId("my-assistant")).toHaveAttribute(
      "data-api-url",
      "http://127.0.0.1:8123",
    );
    expect(screen.getByTestId("my-assistant")).toHaveAttribute(
      "data-assistant-id",
      "agent",
    );
  });

  it("shows a safe retry action only for retryable failures", () => {
    mockUseDesktopBootstrap.mockReturnValue({
      state: {
        phase: "failed",
        error: {
          category: "spawnFailed",
          message: "Agent Server 启动失败。",
          retryable: true,
        },
      },
      retry,
    });

    const { rerender } = render(<WorkbenchRoute />);
    fireEvent.click(screen.getByRole("button", { name: "重试" }));

    expect(retry).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Agent Server 启动失败。",
    );

    mockUseDesktopBootstrap.mockReturnValue({
      state: {
        phase: "failed",
        error: {
          category: "invalidLauncherConfig",
          message: "Agent Server 配置无效。",
          retryable: false,
        },
      },
      retry,
    });
    rerender(<WorkbenchRoute />);

    expect(
      screen.queryByRole("button", { name: "重试" }),
    ).not.toBeInTheDocument();
  });
});
