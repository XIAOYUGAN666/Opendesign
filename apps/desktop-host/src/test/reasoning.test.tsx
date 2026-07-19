import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import {
  AssistantRuntimeProvider,
  type ChatModelAdapter,
  type ThreadMessageLike,
  useLocalRuntime,
} from "@assistant-ui/react";
import type { FC, ReactNode } from "react";
import { describe, expect, it } from "vitest";
import {
  ReasoningContent,
  ReasoningRoot,
  ReasoningText,
  ReasoningTrigger,
} from "@/components/assistant-ui/reasoning";
import { Thread } from "@/components/assistant-ui/thread";

const idleAdapter: ChatModelAdapter = {
  async *run() {},
};

const completedReasoning: ThreadMessageLike[] = [
  {
    id: "assistant-reasoning",
    role: "assistant",
    content: [{ type: "reasoning", text: "分析完成" }],
    status: { type: "complete", reason: "stop" },
  },
];

const ReasoningThread: FC = () => {
  const runtime = useLocalRuntime(idleAdapter, {
    initialMessages: completedReasoning,
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <Thread />
    </AssistantRuntimeProvider>
  );
};

const ReasoningHarness = ({
  streaming,
  children = "思考内容",
}: {
  streaming: boolean;
  children?: ReactNode;
}) => (
  <ReasoningRoot streaming={streaming}>
    <ReasoningTrigger active={streaming} />
    <ReasoningContent aria-busy={streaming}>
      <ReasoningText>{children}</ReasoningText>
    </ReasoningContent>
  </ReasoningRoot>
);

describe("desktop reasoning", () => {
  it("renders completed main-thread reasoning with the Ghost variant", async () => {
    const { container } = render(<ReasoningThread />);

    await waitFor(() => {
      expect(
        container.querySelector('[data-slot="reasoning-root"]'),
      ).toBeInTheDocument();
    });

    const root = container.querySelector<HTMLElement>(
      '[data-slot="reasoning-root"]',
    )!;
    expect(root).toHaveAttribute("data-variant", "ghost");
    expect(root).not.toHaveClass("border", "rounded-lg");
  });

  it("auto-opens while reasoning streams and auto-collapses when it ends", () => {
    const { rerender } = render(<ReasoningHarness streaming />);
    const trigger = screen.getByRole("button", { name: "Reasoning" });

    expect(trigger).toHaveAttribute("aria-expanded", "true");

    rerender(<ReasoningHarness streaming={false} />);

    expect(trigger).toHaveAttribute("aria-expanded", "false");
  });

  it("keeps the first manual collapse when the streaming state changes", () => {
    const { rerender } = render(<ReasoningHarness streaming />);
    const trigger = screen.getByRole("button", { name: "Reasoning" });

    fireEvent.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "false");

    rerender(<ReasoningHarness streaming={false} />);
    rerender(<ReasoningHarness streaming />);

    expect(trigger).toHaveAttribute("aria-expanded", "false");
  });
});
