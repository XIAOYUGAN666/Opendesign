import { render, screen } from "@testing-library/react";
import { CircleIcon } from "lucide-react";

import { ToolTimeline } from "@/components/assistant-ui/elements/tool-timeline";

const steps = [
  { id: "one", verb: "读取", chip: "同名", icon: CircleIcon },
  { id: "two", verb: "写入", chip: "同名", icon: CircleIcon },
] as const;

describe("ToolTimeline renderStep seam", () => {
  it("passes visible steps in order and marks only the last visible step active", () => {
    const renderStep = jest.fn(({ step, index, active }) => (
      <div data-testid={`custom-${step.id}`}>{`${index}:${active}`}</div>
    ));

    render(
      <ToolTimeline
        steps={steps}
        visibleSteps={2}
        streaming
        open
        onOpenChange={jest.fn()}
        restingLabel="完成"
        activeLabel="处理中"
        stats={[]}
        renderStep={renderStep}
      />,
    );

    expect(renderStep.mock.calls.map(([value]) => value)).toEqual([
      { step: steps[0], index: 0, active: false },
      { step: steps[1], index: 1, active: true },
    ]);
    expect(screen.getByTestId("custom-one")).toHaveTextContent("0:false");
    expect(screen.getByTestId("custom-two")).toHaveTextContent("1:true");
  });

  it("does not invoke renderStep for hidden steps and accepts null bodies", () => {
    const renderStep = jest.fn(() => null);
    const { container } = render(
      <ToolTimeline
        steps={steps}
        visibleSteps={1}
        streaming={false}
        open
        onOpenChange={jest.fn()}
        restingLabel="完成"
        activeLabel="处理中"
        stats={[]}
        renderStep={renderStep}
      />,
    );

    expect(renderStep).toHaveBeenCalledTimes(1);
    expect(container.querySelector('[data-slot="tool-timeline"]')).toBeInTheDocument();
    expect(screen.queryByText("读取")).not.toBeInTheDocument();
  });

  it("keeps the stock controlled disclosure and default row", () => {
    const onOpenChange = jest.fn();
    render(
      <ToolTimeline
        steps={[steps[0]]}
        visibleSteps={1}
        streaming
        open
        onOpenChange={onOpenChange}
        restingLabel="完成"
        activeLabel="处理中"
        stats={[{ file: "a.ts", added: 1, removed: 2 }]}
      />,
    );

    expect(screen.getByText("读取")).toBeInTheDocument();
    expect(screen.getByText("同名")).toBeInTheDocument();
    expect(screen.getByText("a.ts")).toBeInTheDocument();
    expect(screen.getByText("+1")).toBeInTheDocument();
    expect(screen.getByText("−2")).toBeInTheDocument();
    expect(screen.getByRole("button").querySelector("svg")).toHaveClass(
      "motion-reduce:transition-none",
    );
  });
});
