import { fireEvent, render, screen } from "@testing-library/react";

import { MyAssistant } from "@/features/chat/MyAssistant";
import { useAgentServerRuntime } from "@/lib/backend/lifecycle/agent-runtime";
import { useApiServerRuntime } from "@/lib/backend/lifecycle/api-server-provider";
import ChatPage from "@/app/(chat)/page";

jest.mock("@/features/chat/MyAssistant", () => ({
  MyAssistant: jest.fn(() => <div data-testid="my-assistant" />),
}));
jest.mock("@/lib/backend/lifecycle/agent-runtime", () => ({
  useAgentServerRuntime: jest.fn(),
}));

const mockUseRuntime = jest.mocked(useAgentServerRuntime);
const mockMyAssistant = jest.mocked(MyAssistant);
const retry = jest.fn(async () => undefined);
jest.mock("@/lib/backend/lifecycle/api-server-provider", () => ({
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
  ] as const)("renders %s as a text-free conversation skeleton", (phase) => {
    mockUseRuntime.mockReturnValue({ state: { phase }, retry });

    render(<ChatPage />);

    const status = screen.getByRole("status", { name: "正在加载对话" });
    expect(status.textContent).toBe("");
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(status.querySelectorAll('[data-slot="skeleton"]')).toHaveLength(8);
    expect(
      document.querySelector('[data-slot="spinner"]'),
    ).not.toBeInTheDocument();
    expect(mockMyAssistant).not.toHaveBeenCalled();
  });

  test.each([
    { category: "developmentEnvironmentUnavailable", retryable: false },
    { category: "portAllocationFailed", retryable: true },
    { category: "spawnFailed", retryable: true },
    { category: "readinessTimeout", retryable: true },
    { category: "serverExited", retryable: true },
    { category: "contractViolation", retryable: true },
    { category: "browserDevelopmentUnavailable", retryable: false },
    { category: "browserAgentServerUnavailable", retryable: true },
    { category: "browserAgentServerUnexpectedResponder", retryable: true },
  ] as const)("renders $category with generic copy", (error) => {
    mockUseRuntime.mockReturnValue({
      state: { phase: "failed", error },
      retry,
    });

    render(<ChatPage />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      error.retryable
        ? /^暂时无法连接对话重试$/
        : /^暂时无法连接对话请稍后再试。$/,
    );
    const button = screen.queryByRole("button", { name: "重试" });
    if (error.retryable) {
      expect(button).toBeInTheDocument();
      fireEvent.click(button!);
      expect(retry).toHaveBeenCalledTimes(1);
    } else {
      expect(button).not.toBeInTheDocument();
    }
  });

  test("shows generic recovery and delegates retry to the connection", () => {
    mockUseRuntime.mockReturnValue({
      state: {
        phase: "failed",
        error: { category: "runtimeReconciliationFailed", retryable: true },
      },
      retry,
    });

    render(<ChatPage />);

    expect(screen.getByRole("alert")).toHaveTextContent("暂时无法连接对话");
    fireEvent.click(screen.getByRole("button", { name: "重试" }));
    expect(retry).toHaveBeenCalledTimes(1);
    expect(retryApi).not.toHaveBeenCalled();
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

    render(<ChatPage />);

    expect(mockMyAssistant).toHaveBeenCalledTimes(1);
  });
});
