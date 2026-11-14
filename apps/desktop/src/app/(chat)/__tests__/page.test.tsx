import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { MyAssistant, useAgentServerRuntime } from "@/components/MyAssistant";
import { useApiServerRuntime } from "@/components/api-server-provider";
import ChatPage from "@/app/(chat)/page";

jest.mock("@/components/MyAssistant", () => ({
  MyAssistant: jest.fn(() => <div data-testid="my-assistant" />),
  useAgentServerRuntime: jest.fn(),
}));

const mockUseRuntime = jest.mocked(useAgentServerRuntime);
const mockMyAssistant = jest.mocked(MyAssistant);
const retry = jest.fn(async () => undefined);
jest.mock("@/components/api-server-provider", () => ({
  useApiServerRuntime: jest.fn(),
}));
const retryApi = jest.fn(async () => undefined);

describe("Chat page", () => {
  beforeEach(() => {
    mockUseRuntime.mockReset();
    mockMyAssistant.mockClear();
    retry.mockClear();
    retryApi.mockReset().mockResolvedValue(undefined);
    jest.mocked(useApiServerRuntime).mockReturnValue({
      state: {
        phase: "failed",
        error: { category: "serverExited", retryable: true },
      },
      retry: retryApi,
    });
  });

  test.each([
    "selectingClient",
    "booting",
    "startingAgentServer",
    "waitingForReadiness",
  ] as const)("renders %s as a text-free skeleton", (phase) => {
    mockUseRuntime.mockReturnValue({ state: { phase }, retry });

    render(<ChatPage />);

    const status = screen.getByRole("status", { name: "正在加载对话" });
    expect(status.textContent).toBe("");
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(status.querySelector('[data-slot="skeleton"]')).toBeInTheDocument();
    expect(
      document.querySelector('[data-slot="spinner"]'),
    ).not.toBeInTheDocument();
    expect(mockMyAssistant).not.toHaveBeenCalled();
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

    render(<ChatPage />);

    expect(screen.getByRole("alert")).toHaveTextContent(message);
    const button = screen.queryByRole("button", { name: "重新加载" });
    if (error.retryable) {
      expect(button).toBeInTheDocument();
      fireEvent.click(button!);
      expect(retry).toHaveBeenCalledTimes(1);
    } else {
      expect(button).not.toBeInTheDocument();
    }
  });

  test.each([false, true])(
    "retries the failed API before Agent reconciliation (API failure: %s)",
    async (apiFails) => {
      if (apiFails) retryApi.mockRejectedValueOnce(new Error());
      mockUseRuntime.mockReturnValue({
        state: {
          phase: "failed",
          error: { category: "runtimeReconciliationFailed", retryable: true },
        },
        retry,
      });

      render(<ChatPage />);
      fireEvent.click(screen.getByRole("button", { name: "重新加载" }));
      expect(retryApi).toHaveBeenCalledTimes(1);
      expect(retry).not.toHaveBeenCalled();
      if (!apiFails)
        await waitFor(() => expect(retry).toHaveBeenCalledTimes(1));
    },
  );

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

    render(<ChatPage />);

    expect(mockMyAssistant).toHaveBeenCalledTimes(1);
  });
});
