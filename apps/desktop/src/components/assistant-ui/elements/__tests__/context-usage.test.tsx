import { fireEvent, render, screen } from "@testing-library/react";
import { ContextUsageRing } from "../context-usage";
import { ContextCompaction } from "../tool-ui/context-compaction";

it("shows reported input, estimated categories, and the threshold without extra copy", async () => {
  render(<ContextUsageRing usage={{
    threadId: "thread", runId: "run", requestSequence: 1, modelId: "test:model",
    effectiveInputLimit: 922000, contextWindow: 1050000, reportedInputTokens: 41400,
    compactionThresholdPercent: 85,
    estimated: { system: 13000, messages: 30000, tools: 23000, other: 4000 },
  }} />);
  fireEvent.focus(screen.getByRole("button", { name: "上下文用量" }));
  expect(await screen.findByText("上下文已用 4.5%")).toBeVisible();
  expect(screen.getByText("41.4K / 1M")).toBeVisible();
  expect(screen.queryByText(/922K/i)).not.toBeInTheDocument();
  for (const category of ["系统指令", "对话消息", "工具上下文", "其他开销"]) {
    expect(screen.getByText(category)).toBeVisible();
  }
  expect(screen.getByLabelText("自动压缩阈值")).toHaveStyle({ left: "85%" });
  expect(screen.queryByText("test:model")).not.toBeInTheDocument();
});

it("copies the complete collapsed conversation summary", async () => {
  const writeText = jest.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
  const summary = "一行对话摘要\n".repeat(100);
  render(<ContextCompaction record={{ threadId: "t", runId: "r", requestSequence: 1, summary }} />);
  fireEvent.click(screen.getByRole("button", { name: "压缩上下文" }));
  expect(screen.getByLabelText("压缩后的对话摘要")).toHaveClass("overflow-auto");
  fireEvent.click(screen.getByRole("button", { name: "复制摘要" }));
  expect(writeText).toHaveBeenCalledWith(summary);
});
