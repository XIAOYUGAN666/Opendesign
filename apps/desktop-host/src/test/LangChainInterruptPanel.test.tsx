import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { LangChainInterruptPanel } from "@/assistant/interrupts/LangChainInterruptPanel";
import { LangGraphRunConfigProvider } from "@/assistant/interrupts/LangGraphRunConfigProvider";

const mocks = vi.hoisted(() => ({
  interrupt: undefined as unknown,
  interrupts: [] as unknown[],
  respond: vi.fn(),
  respondAll: vi.fn(),
  onRunStart: undefined as (() => void) | undefined,
  stream: undefined as unknown,
  runConfig: {
    custom: {
      model: "openai:gpt-5.4-nano-2026-03-17",
      reasoning_effort: "medium",
    },
  },
}));

vi.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({
      composer: { runConfig: mocks.runConfig },
      threads: { mainThreadId: "thread-1" },
    }),
  useAuiEvent: (
    event: string,
    callback: () => void,
  ) => {
    if (event === "thread.runStart") {
      mocks.onRunStart = callback;
    }
  },
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainInterruptState: () => mocks.interrupt,
  useLangChainInterrupts: () => mocks.interrupts,
  useLangChainRespond: () => mocks.respond,
  useLangChainRespondAll: () => mocks.respondAll,
  useLangChainStream: () => mocks.stream,
}));

describe("LangChainInterruptPanel", () => {
  beforeEach(() => {
    mocks.interrupt = undefined;
    mocks.interrupts = [];
    mocks.respond.mockReset();
    mocks.respondAll.mockReset();
    mocks.stream = undefined;
    mocks.onRunStart = undefined;
    mocks.runConfig = {
      custom: {
        model: "openai:gpt-5.4-nano-2026-03-17",
        reasoning_effort: "medium",
      },
    };
  });

  it("shows a durable confirmation panel for a single action interrupt", () => {
    mocks.interrupts = [
      {
        id: "interrupt-1",
        value: {
          action_requests: [{ name: "run_rfem_script", args: {} }],
          review_configs: [
            {
              action_name: "run_rfem_script",
              allowed_decisions: ["approve", "reject"],
            },
          ],
        },
      },
    ];

    render(<LangChainInterruptPanel />);

    expect(screen.getByText("需要确认")).toBeTruthy();
    expect(screen.getByRole("button", { name: "继续" })).toBeTruthy();
  });

  it("responds to a multi-action interrupt with one decision per action", () => {
    mocks.interrupts = [
      {
        id: "interrupt-1",
        value: {
          action_requests: [
            { name: "write_file", args: { path: "a.txt" } },
            { name: "edit_file", args: { path: "b.txt" } },
          ],
          review_configs: [
            {
              action_name: "write_file",
              allowed_decisions: ["approve", "reject"],
            },
            {
              action_name: "edit_file",
              allowed_decisions: ["approve", "reject"],
            },
          ],
        },
      },
    ];

    render(<LangChainInterruptPanel />);
    fireEvent.click(screen.getByRole("button", { name: "继续" }));

    expect(mocks.respond).toHaveBeenCalledWith(
      { decisions: [{ type: "approve" }, { type: "approve" }] },
      {
        interruptId: "interrupt-1",
        config: {
          configurable: {
            model: "openai:gpt-5.4-nano-2026-03-17",
            reasoning_effort: "medium",
          },
        },
      },
    );
    expect(mocks.respondAll).not.toHaveBeenCalled();
  });

  it("uses the run config captured when the interrupted run started", () => {
    mocks.interrupts = [
      {
        id: "interrupt-1",
        value: {
          action_requests: [{ name: "run_rfem_script", args: {} }],
          review_configs: [
            {
              action_name: "run_rfem_script",
              allowed_decisions: ["approve", "reject"],
            },
          ],
        },
      },
    ];

    const view = render(
      <LangGraphRunConfigProvider>
        <LangChainInterruptPanel />
      </LangGraphRunConfigProvider>,
    );
    mocks.onRunStart?.();
    mocks.runConfig = {
      custom: {
        model: "openai:gpt-5.4-mini-2026-03-17",
        reasoning_effort: "high",
      },
    };
    view.rerender(
      <LangGraphRunConfigProvider>
        <LangChainInterruptPanel />
      </LangGraphRunConfigProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "继续" }));

    expect(mocks.respond).toHaveBeenCalledWith(
      { decisions: [{ type: "approve" }] },
      {
        interruptId: "interrupt-1",
        config: {
          configurable: {
            model: "openai:gpt-5.4-nano-2026-03-17",
            reasoning_effort: "medium",
          },
        },
      },
    );
  });

  it("recovers an active interrupt from the current LangGraph thread state", async () => {
    const getState = vi.fn().mockResolvedValue({
      tasks: [
        {
          interrupts: [
            {
              id: "interrupt-recovered",
              value: {
                action_requests: [{ name: "run_rfem_script", args: {} }],
                review_configs: [
                  {
                    action_name: "run_rfem_script",
                    allowed_decisions: ["approve", "reject"],
                  },
                ],
              },
            },
          ],
        },
      ],
    });
    mocks.stream = {
      client: { threads: { getState } },
      isLoading: false,
      threadId: "thread-active-interrupt",
    };

    render(<LangChainInterruptPanel />);

    await screen.findByRole("button", { name: "继续" });
    expect(getState).toHaveBeenCalledWith("thread-active-interrupt");

    fireEvent.click(screen.getByRole("button", { name: "继续" }));

    expect(mocks.respond).toHaveBeenCalledWith(
      { decisions: [{ type: "approve" }] },
      {
        interruptId: "interrupt-recovered",
        config: {
          configurable: {
            model: "openai:gpt-5.4-nano-2026-03-17",
            reasoning_effort: "medium",
          },
        },
      },
    );
  });

  it("responds to multiple pending interrupts in one batched resume", () => {
    mocks.interrupts = [
      {
        id: "interrupt-1",
        value: {
          action_requests: [{ name: "write_file", args: { path: "a.txt" } }],
          review_configs: [
            {
              action_name: "write_file",
              allowed_decisions: ["approve", "reject"],
            },
          ],
        },
      },
      {
        id: "interrupt-2",
        value: {
          action_requests: [{ name: "edit_file", args: { path: "b.txt" } }],
          review_configs: [
            {
              action_name: "edit_file",
              allowed_decisions: ["approve", "reject"],
            },
          ],
        },
      },
    ];

    render(<LangChainInterruptPanel />);
    fireEvent.click(screen.getByRole("button", { name: "拒绝" }));

    expect(mocks.respondAll).toHaveBeenCalledWith(
      {
        "interrupt-1": { decisions: [{ type: "reject" }] },
        "interrupt-2": { decisions: [{ type: "reject" }] },
      },
      {
        config: {
          configurable: {
            model: "openai:gpt-5.4-nano-2026-03-17",
            reasoning_effort: "medium",
          },
        },
      },
    );
    expect(mocks.respond).not.toHaveBeenCalled();
  });
});
