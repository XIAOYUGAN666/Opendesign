import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";

type MockPart = {
  type: "reasoning" | "text" | "tool-call";
  text?: string;
  unstable_summary?: string;
};

type MockPanelProps = {
  steps: Array<{ title: string; body: string }>;
  visibleSteps: number;
  streaming: boolean;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  restingLabel: string;
};

const mockState = {
  message: {
    role: "assistant" as const,
    parts: [] as MockPart[],
    metadata: {
      timing: { totalStreamTime: 2_100 } as
        | { totalStreamTime: number }
        | undefined,
    },
  },
};

let mockPanelProps: MockPanelProps | undefined;

function MockReasoningPanel(props: MockPanelProps) {
  mockPanelProps = props;
  return (
    <section data-slot="reasoning-panel" data-open={props.open}>
      <button
        type="button"
        onClick={() => props.onOpenChange(!props.open)}
      >
        {props.restingLabel}
      </button>
      {props.open && (
        <ol>
          {props.steps.slice(0, props.visibleSteps).map((step) => (
            <li key={`${step.title}-${step.body}`}>
              <span>{step.title}</span>
              <span>{step.body}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: typeof mockState) => unknown) =>
    selector(mockState),
  useMessageTiming: () => mockState.message.metadata.timing,
}));

jest.mock("@/components/assistant-ui/elements/reasoning-panel", () => ({
  ReasoningPanel: MockReasoningPanel,
}));

import {
  StaticReasoningGroup,
  type StaticReasoningGroupProps,
} from "@/components/assistant-ui/elements/reasoning-panel.aui";

function makeGroup(
  status: "running" | "complete",
  indices = [0, 1, 2],
): StaticReasoningGroupProps["group"] {
  return {
    type: "group-reasoning",
    status: { type: status },
    counts: { running: status === "running" ? indices.length : 0, complete: status === "complete" ? indices.length : 0, incomplete: 0, requiresAction: 0 },
    indices,
  } as StaticReasoningGroupProps["group"];
}

function renderGroup(
  status: "running" | "complete" = "running",
  indices = [0, 1, 2],
) {
  return render(<StaticReasoningGroup group={makeGroup(status, indices)} />);
}

describe("StaticReasoningGroup", () => {
  beforeEach(() => {
    mockState.message.parts = [
      {
        type: "reasoning",
        text: "先检查边界。",
        unstable_summary: "检查输入",
      },
      { type: "text", text: "不应出现在思考步骤中。" },
      { type: "reasoning", text: "再整理结果。" },
    ];
    mockState.message.metadata.timing = { totalStreamTime: 2_100 };
    mockPanelProps = undefined;
  });

  it("maps only reasoning parts to ordered titled steps", () => {
    renderGroup();

    expect(mockPanelProps).toMatchObject({
      steps: [
        { title: "检查输入", body: "先检查边界。" },
        { title: "Thinking", body: "再整理结果。" },
      ],
      visibleSteps: 2,
      streaming: true,
      open: true,
      restingLabel: "Thought for 2s",
    });
    expect(screen.getByText("先检查边界。")).toBeInTheDocument();
    expect(screen.getByText("再整理结果。")).toBeInTheDocument();
    expect(screen.queryByText("不应出现在思考步骤中。")).not.toBeInTheDocument();
  });

  it("does not render when the selected group has no reasoning parts", () => {
    mockState.message.parts = [{ type: "text", text: "普通回复" }];

    renderGroup("running", [0]);

    expect(screen.queryByTestId("reasoning-panel")).not.toBeInTheDocument();
    expect(mockPanelProps).toBeUndefined();
  });

  it("collapses after streaming settles when the reader has not changed the disclosure", () => {
    const view = renderGroup();
    expect(mockPanelProps?.open).toBe(true);

    view.rerender(<StaticReasoningGroup group={makeGroup("complete")} />);

    expect(mockPanelProps?.open).toBe(false);
    expect(screen.getByRole("button", { name: "Thought for 2s" })).toBeInTheDocument();
  });

  it("preserves a manual disclosure choice across streaming transitions", () => {
    const view = renderGroup();
    fireEvent.click(screen.getByRole("button", { name: "Thought for 2s" }));
    view.rerender(<StaticReasoningGroup group={makeGroup("complete")} />);
    expect(mockPanelProps?.open).toBe(false);

    fireEvent.click(screen.getByRole("button", { name: "Thought for 2s" }));
    view.rerender(<StaticReasoningGroup group={makeGroup("running")} />);
    expect(mockPanelProps?.open).toBe(true);

    view.rerender(<StaticReasoningGroup group={makeGroup("complete")} />);
    expect(mockPanelProps?.open).toBe(true);
  });

  it("uses the completion fallback when timing is unavailable", () => {
    mockState.message.metadata.timing = undefined as never;

    renderGroup("complete");

    expect(mockPanelProps?.restingLabel).toBe("Done thinking");
  });
});
