import { fireEvent, render, screen } from "@testing-library/react";

import { MyAssistant } from "@/components/MyAssistant";
import { useAgentServerLifecycle } from "@/hooks/use-agent-server-lifecycle";
import ConversationPage from "@/app/(chat)/(conversation)/page";

jest.mock("@/hooks/use-agent-server-lifecycle", () => ({
  useAgentServerLifecycle: jest.fn(),
}));

jest.mock("@/components/MyAssistant", () => ({
  MyAssistant: jest.fn(() => <div data-testid="my-assistant" />),
}));

const mockUseLifecycle = jest.mocked(useAgentServerLifecycle);
const mockMyAssistant = jest.mocked(MyAssistant);
const retry = jest.fn(async () => undefined);

describe("Conversation page", () => {
  beforeEach(() => {
    mockUseLifecycle.mockReset();
    mockMyAssistant.mockClear();
    retry.mockClear();
  });

  test.each([
    ["selectingClient", "正在初始化桌面连接…"],
    ["booting", "正在初始化 Agent Server…"],
    ["startingAgentServer", "正在启动 Agent Server…"],
    ["waitingForReadiness", "正在等待 Agent Server 就绪…"],
  ] as const)("renders %s as a status", (phase, message) => {
    mockUseLifecycle.mockReturnValue({ state: { phase }, retry });

    render(<ConversationPage />);

    expect(screen.getByRole("status")).toHaveTextContent(message);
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
  ] as const)("renders $category safely", ({ message, error }) => {
    mockUseLifecycle.mockReturnValue({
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
    mockUseLifecycle.mockReturnValue({
      state: {
        phase: "ready",
        connection: {
          agentServerUrl: "http://127.0.0.1:8123",
          assistantId: "agent",
        },
      },
      retry,
    });

    render(<ConversationPage />);

    expect(mockMyAssistant).toHaveBeenCalledWith(
      {
        apiUrl: "http://127.0.0.1:8123",
        assistantId: "agent",
      },
      undefined,
    );
  });
});
