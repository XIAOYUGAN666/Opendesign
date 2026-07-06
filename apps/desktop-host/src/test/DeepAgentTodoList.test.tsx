import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DeepAgentTodoList } from "@/assistant/todoList/DeepAgentTodoList";

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainState: () => [
    { content: "读取上下文", status: "completed" },
    { content: "生成计划", status: "in_progress" },
    { content: "等待审批", status: "pending" },
  ],
}));

describe("DeepAgentTodoList", () => {
  it("renders todos from LangChain stream state", () => {
    render(<DeepAgentTodoList />);
    expect(screen.getByText("读取上下文")).toBeTruthy();
    expect(screen.getByText("生成计划")).toBeTruthy();
    expect(screen.getByText("等待审批")).toBeTruthy();
  });
});
