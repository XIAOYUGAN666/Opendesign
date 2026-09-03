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

  test("renders a safe retryable failure through shadcn Alert", () => {
    mockUseLifecycle.mockReturnValue({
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

    render(<ConversationPage />);
    fireEvent.click(screen.getByRole("button", { name: "重试" }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Agent Server 启动失败。",
    );
    expect(retry).toHaveBeenCalledTimes(1);
  });

  test("does not render retry for a non-retryable failure", () => {
    mockUseLifecycle.mockReturnValue({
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

    render(<ConversationPage />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Agent Server 配置无效。",
    );
    expect(
      screen.queryByRole("button", { name: "重试" }),
    ).not.toBeInTheDocument();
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
