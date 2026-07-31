import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ThreadRuntimeStatus } from "@/assistant/ThreadRuntimeStatus";

const mocks = vi.hoisted(() => ({
  error: undefined as unknown,
  state: {
    thread: { isLoading: false },
  },
  stream: undefined as { isThreadLoading: boolean } | undefined,
}));

vi.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: typeof mocks.state) => unknown) =>
    selector(mocks.state),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainError: () => mocks.error,
  useLangChainStream: () => mocks.stream,
}));

describe("ThreadRuntimeStatus", () => {
  beforeEach(() => {
    mocks.error = undefined;
    mocks.state.thread.isLoading = false;
    mocks.stream = undefined;
  });

  it("keeps a fresh idle task clear of loading and error chrome", () => {
    render(<ThreadRuntimeStatus />);

    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows a visible status while assistant-ui hydrates a persisted thread", () => {
    mocks.state.thread.isLoading = true;

    render(<ThreadRuntimeStatus />);

    expect(screen.getByRole("status", { name: "正在加载任务" })).toBeInTheDocument();
  });

  it("also reflects LangChain stream hydration and surfaces its error", () => {
    mocks.stream = { isThreadLoading: true };
    mocks.error = new Error("LangGraph thread was not found");

    render(<ThreadRuntimeStatus />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "LangGraph thread was not found",
    );
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });
});
