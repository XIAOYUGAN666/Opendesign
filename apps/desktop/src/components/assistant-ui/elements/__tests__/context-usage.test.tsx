import { fireEvent, render, screen } from "@testing-library/react";
import { ContextUsageRing } from "../context-usage";
import { ContextCompaction } from "../tool-ui/context-compaction";

it("shows the last reported total and only input and output details", async () => {
  render(<ContextUsageRing usage={{
    threadId: "thread", runId: "run", requestSequence: 1, modelId: "test:model",
    contextWindow: 1050000, compactionTriggerTokens: 783700,
    inputTokens: 41400, outputTokens: 16500, totalTokens: 57900,
  }} />);
  fireEvent.focus(screen.getByRole("button", { name: "上下文用量" }));
  expect(await screen.findByText("上下文已用 6%")).toBeVisible();
  expect(screen.getByText("57,900 / 1M")).toBeVisible();
  expect(screen.getByText("输入")).toBeVisible();
  expect(screen.getByText("41,400")).toBeVisible();
  expect(screen.getByText("输出")).toBeVisible();
  expect(screen.getByText("16,500")).toBeVisible();
  expect(screen.getAllByRole("term")).toHaveLength(2);
  expect(screen.getByLabelText("自动压缩阈值")).toBeVisible();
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
