import { render, screen } from "@testing-library/react";

const state = {
  message: { isLast: true, status: { type: "running" }, parts: [] as unknown[] },
  thread: { isRunning: true },
};

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (value: typeof state) => unknown) => selector(state),
}));

import {
  AssistantThinkingStatus,
  deriveThinkingLabel,
} from "@/components/assistant-ui/elements/assistant-thinking-status";

describe("assistant thinking status", () => {
  it.each([
    [{ messageIsLast: true, messageRunning: true, threadRunning: true, paused: false, parts: [] }, "正在思考"],
    [{ messageIsLast: true, messageRunning: true, threadRunning: true, paused: false, parts: [{ type: "tool-call", toolName: "search", status: { type: "running" } }] }, "正在运行工具 · search"],
    [{ messageIsLast: true, messageRunning: true, threadRunning: true, paused: false, parts: [{ type: "tool-call", toolName: "a", status: { type: "running" } }, { type: "tool-call", toolName: "b", status: { type: "running" } }] }, "正在运行 2 个工具"],
    [{ messageIsLast: true, messageRunning: true, threadRunning: true, paused: true, parts: [] }, undefined],
    [{ messageIsLast: true, messageRunning: true, threadRunning: true, paused: false, parts: [{ type: "text" }] }, undefined],
  ])("derives bounded public activity labels", (input, expected) => {
    expect(deriveThinkingLabel(input)).toBe(expected);
  });

  it("renders one message-local live status without a timer", () => {
    const interval = jest.spyOn(window, "setInterval");
    render(<AssistantThinkingStatus paused={false} />);
    const status = screen.getByRole("status", { name: "正在思考" });
    expect(status).toHaveAttribute("data-slot", "aui_assistant-thinking-status");
    expect(interval).not.toHaveBeenCalled();
    interval.mockRestore();
  });
});
