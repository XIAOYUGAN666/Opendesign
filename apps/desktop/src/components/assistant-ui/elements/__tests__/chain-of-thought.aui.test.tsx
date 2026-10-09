import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { AssistantState } from "@assistant-ui/react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";

jest.mock("@assistant-ui/react", () => ({
  groupPartByType:
    (groups: Record<string, string[]>) => (part: { type: string }) =>
      groups[part.type] ?? [],
}));
import {
  ChainOfThought,
  chainOfThoughtPresentation,
} from "../chain-of-thought.aui";

type Parts = AssistantState["message"]["parts"];
const complete = { type: "complete", reason: "stop" } as const;
const running = { type: "running" } as const;
const text = (value: string) => ({
  type: "text",
  text: value,
  status: { type: "complete" },
});
const reasoning = (active = false) => ({
  type: "reasoning",
  text: "思考",
  status: { type: active ? "running" : "complete" },
});
const tool = (status = "complete") => ({
  type: "tool-call",
  toolCallId: "call",
  toolName: "read_file",
  args: {},
  argsText: "{}",
  status: { type: status },
});
const presentation = (
  parts: unknown[],
  status: AssistantState["message"]["status"] = running,
) => chainOfThoughtPresentation(parts as Parts, status);

describe("official chain presentation", () => {
  it("moves screenshot commentary inside as soon as a tool or reasoning arrives", () => {
    const commentary = text("I'll check the current Rhino document state.");
    expect(presentation([reasoning(), commentary]).phase).toBe("reply");
    const next = presentation([
      reasoning(),
      commentary,
      tool(),
      reasoning(true),
    ]);
    expect(next.phase).toBe("processing");
    expect(next.processText.has(commentary as Parts[number])).toBe(true);
  });
  it("keeps every trailing reply part and only groups earlier commentary", () => {
    const before = text("说明");
    const first = text("回答一");
    const second = text("回答二");
    const next = presentation([before, tool(), first, second]);
    expect(next.phase).toBe("reply");
    expect([...next.processText]).toEqual([before]);
    expect(presentation([first, second], complete).processText.size).toBe(0);
  });
  it("does not publish a reply while tools or approval still need action", () => {
    for (const state of ["running", "requires-action"]) {
      const tail = text("待确认结论");
      const next = presentation([tool(state), tail]);
      expect(next.phase).toBe("processing");
      expect(next.processText.has(tail as Parts[number])).toBe(true);
    }
    expect(
      presentation([tool(), text("结论")], {
        type: "requires-action",
        reason: "interrupt",
      }).phase,
    ).toBe("paused");
  });
  it("preserves stopped and failed states instead of claiming completion", () => {
    expect(
      presentation([tool(), text("部分回答")], {
        type: "incomplete",
        reason: "cancelled",
      }).phase,
    ).toBe("paused");
    expect(
      presentation([tool()], {
        type: "incomplete",
        reason: "error",
        error: "fixture",
      }).phase,
    ).toBe("paused");
    expect(presentation([], running).phase).toBe("processing");
    expect(presentation([text(" ")], running).phase).toBe("processing");
  });
  it("locks only the outer disclosure for clicks, Enter and Space", async () => {
    const user = userEvent.setup();
    render(
      <ChainOfThought phase="processing" status={running}>
        <Collapsible>
          <CollapsibleTrigger>内部详情</CollapsibleTrigger>
          <CollapsibleContent>工具参数</CollapsibleContent>
        </Collapsible>
      </ChainOfThought>,
    );
    const outer = screen.getByRole("button", { name: "正在处理" });
    expect(outer).toHaveAttribute("aria-disabled", "true");
    await user.click(outer);
    expect(outer).toHaveAttribute("aria-expanded", "true");
    outer.focus();
    await user.keyboard("{Enter}");
    expect(outer).toHaveAttribute("aria-expanded", "true");
    await user.keyboard(" ");
    expect(outer).toHaveAttribute("aria-expanded", "true");
    await user.click(screen.getByRole("button", { name: "内部详情" }));
    expect(screen.getByText("工具参数")).toBeVisible();
  });
  it("collapses once on reply, preserves user choice across tokens, and relocks on new activity", async () => {
    const user = userEvent.setup();
    const view = render(
      <ChainOfThought phase="processing" status={running}>
        原过程
      </ChainOfThought>,
    );
    view.rerender(
      <ChainOfThought phase="reply" status={running}>
        原过程
      </ChainOfThought>,
    );
    const trigger = screen.getByRole("button", { name: "过程记录" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    await user.click(trigger);
    view.rerender(
      <ChainOfThought phase="reply" status={running}>
        更多 token
      </ChainOfThought>,
    );
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    view.rerender(
      <ChainOfThought phase="reply" status={complete}>
        完整回复
      </ChainOfThought>,
    );
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    view.rerender(
      <ChainOfThought phase="processing" status={running}>
        新工具
      </ChainOfThought>,
    );
    expect(trigger).toHaveAttribute("aria-disabled", "true");
    expect(trigger).toHaveAttribute("aria-expanded", "true");
  });
  it("allows inspecting paused approval and reopens on resume", async () => {
    const user = userEvent.setup();
    const view = render(
      <ChainOfThought
        phase="paused"
        status={{ type: "requires-action", reason: "interrupt" }}
      >
        待审批工具
      </ChainOfThought>,
    );
    const trigger = screen.getByRole("button", { name: "等待审批" });
    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    view.rerender(
      <ChainOfThought phase="processing" status={running}>
        恢复工具
      </ChainOfThought>,
    );
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(trigger).toHaveAttribute("aria-disabled", "true");
  });
});
