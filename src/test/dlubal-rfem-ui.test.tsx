import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ChatLayout } from "../components/ChatLayout";
import AdminPage from "../features/admin/pages/AdminPage";

Object.defineProperty(HTMLElement.prototype, "scrollTo", {
  configurable: true,
  value: vi.fn(),
});

vi.mock("@langchain/react", () => ({
  useStream: () => ({
    messages: [],
    toolCalls: [],
    interrupts: [],
    interrupt: undefined,
    values: { messages: [] },
    isLoading: false,
    error: null,
    threadId: "thread-a",
    client: {
      threads: { search: vi.fn().mockResolvedValue([]) },
      runs: { cancel: vi.fn() },
    },
    submit: vi.fn(),
    stop: vi.fn(),
  }),
}));

afterEach(() => {
  cleanup();
  window.localStorage.clear();
});

describe("Dlubal and RFEM UI", () => {
  it("shows thread-scoped Dlubal and RFEM capability controls in chat", async () => {
    render(<ChatLayout />);

    expect(await screen.findByRole("button", { name: "Dlubal 知识库" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "连接 RFEM" })).toBeInTheDocument();
    expect(screen.getByText("Event streaming")).toBeInTheDocument();
  });

  it("shows complete admin areas for knowledge, indexing, RFEM, policies, and audit", () => {
    render(<AdminPage />);

    expect(screen.getByText("知识来源")).toBeInTheDocument();
    expect(screen.getByText("索引任务")).toBeInTheDocument();
    expect(screen.getByText("网页抓取")).toBeInTheDocument();
    expect(screen.getByText("RFEM MCP")).toBeInTheDocument();
    expect(screen.getByText("工具策略与审计")).toBeInTheDocument();
  });
});
