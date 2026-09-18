import { fireEvent, render, screen } from "@testing-library/react";

import { MyAssistant, useAgentServerRuntime } from "@/components/MyAssistant";
import ConversationPage from "@/app/(chat)/(conversation)/page";

jest.mock("@/components/MyAssistant", () => ({
  MyAssistant: jest.fn(() => <div data-testid="my-assistant" />),
  useAgentServerRuntime: jest.fn(),
}));

const mockUseRuntime = jest.mocked(useAgentServerRuntime);
const mockMyAssistant = jest.mocked(MyAssistant);
const retry = jest.fn(async () => undefined);

describe("Conversation page", () => {
  beforeEach(() => {
    mockUseRuntime.mockReset();
    mockMyAssistant.mockClear();
    retry.mockClear();
  });

  test.each([
    ["selectingClient", "正在初始化桌面连接…"],
    ["booting", "正在初始化 Agent Server…"],
    ["startingAgentServer", "正在启动 Agent Server…"],
    ["waitingForReadiness", "正在等待 Agent Server 就绪…"],
  ] as const)("renders %s as a status", (phase, message) => {
    mockUseRuntime.mockReturnValue({ state: { phase }, retry });

    render(<ConversationPage />);

    const status = screen.getByRole("status");
    expect(status).toHaveTextContent(message);
    expect(status).toHaveAttribute("aria-label", message);
    expect(screen.getByText(message)).toHaveClass("sr-only");
    expect(
      document.querySelectorAll('[data-slot="skeleton"]').length,
    ).toBeGreaterThan(0);
  });

  test.each([
    {
      category: "developmentEnvironmentUnavailable",
      message:
        "Agent Server 开发环境不可用。请完成开发环境配置后重新启动 OpenDesign。",
      error: {
        category: "developmentEnvironmentUnavailable",
        retryable: false,
      },
    },
    {
      category: "portAllocationFailed",
      message: "无法为 Agent Server 分配本地端口。",
      error: { category: "portAllocationFailed", retryable: true },
    },
    {
      category: "spawnFailed",
      message: "Agent Server 启动失败。",
      error: { category: "spawnFailed", retryable: true },
    },
    {
      category: "readinessTimeout",
      message: "等待 Agent Server 就绪超时。",
      error: { category: "readinessTimeout", retryable: true },
    },
    {
      category: "serverExited",
      message: "Agent Server 已意外退出。",
      error: { category: "serverExited", retryable: true },
    },
    {
      category: "contractViolation",
      message: "Desktop 收到了无效的 Agent Server lifecycle 响应。",
      error: { category: "contractViolation", retryable: true },
    },
    {
      category: "browserDevelopmentUnavailable",
      message: "浏览器完整模式未启用。请使用 pnpm run dev:browser 启动。",
      error: { category: "browserDevelopmentUnavailable", retryable: false },
    },
    {
      category: "browserAgentServerUnavailable",
      message:
        "未连接到浏览器开发用 Agent Server。请确认 127.0.0.1:2024 已启动后重试。",
      error: { category: "browserAgentServerUnavailable", retryable: true },
    },
    {
      category: "browserAgentServerUnexpectedResponder",
      message: "127.0.0.1:2024 不是预期的 Agent Server。请检查端口占用后重试。",
      error: {
        category: "browserAgentServerUnexpectedResponder",
        retryable: true,
      },
    },
  ] as const)("renders $category safely", ({ message, error }) => {
    mockUseRuntime.mockReturnValue({
      state: { phase: "failed", error },
      retry,
    });

    render(<ConversationPage />);

    expect(screen.getByRole("alert")).toHaveTextContent(message);
    const button = screen.queryByRole("button", { name: "重试" });
    if (error.retryable) {
      expect(button).toBeInTheDocument();
      fireEvent.click(button!);
      expect(retry).toHaveBeenCalledTimes(1);
    } else {
      expect(button).not.toBeInTheDocument();
    }
  });

  test("passes the validated connection to MyAssistant", () => {
    mockUseRuntime.mockReturnValue({
      state: {
        phase: "ready",
        connection: {
          agentServerUrl: "http://127.0.0.1:8123",
          assistantId: "agent",
          uiAccessToken: "agent-ui-access-token",
        },
      },
      retry,
    });

    render(<ConversationPage />);

    expect(mockMyAssistant).toHaveBeenCalledTimes(1);
  });
});
