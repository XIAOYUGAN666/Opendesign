import { createContext, useContext } from "react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AssistantRuntimeProvider,
  MessagePrimitive,
  ThreadPrimitive,
  bindExternalStoreMessage,
  fromThreadMessageLike,
  useExternalStoreRuntime,
  type ThreadMessage,
  type ThreadAssistantMessage,
} from "@assistant-ui/react";
import {
  RootAssistantMessage,
  RunActivityFactsProvider,
  RunActivityHost,
  useRunActivityDisclosure,
  type RunActivityDisclosure,
} from "@/components/chat/run-activity-presentation";
import type { PartComponents } from "@/components/chat/task-presentation";
import {
  getSourceMessageIds,
  parseRunActivityRecord,
} from "@/lib/agent-server/run-activity-contract";

jest.mock("@/lib/agent-server/run-activity-contract", () => ({
  ...jest.requireActual("@/lib/agent-server/run-activity-contract"),
  getSourceMessageIds: jest.fn(
    jest.requireActual("@/lib/agent-server/run-activity-contract")
      .getSourceMessageIds,
  ),
  parseRunActivityRecord: jest.fn(
    jest.requireActual("@/lib/agent-server/run-activity-contract")
      .parseRunActivityRecord,
  ),
}));

const threadId = "00000000-0000-0000-0000-000000000001";
const logicalRunId = "00000000-0000-0000-0000-000000000002";
const transportRunId = "00000000-0000-0000-0000-000000000003";
const base = {
  schemaVersion: 1,
  threadId,
  logicalRunId,
  transportRunId,
  branchCheckpointId: "admission",
};
const summary = {
  ...base,
  recordKind: "run",
  startedAt: "2026-10-10T00:00:00Z",
};
const source = (sourceMessageId: string, classification = "commentary") => ({
  ...base,
  recordKind: "source",
  sourceMessageId,
  classification,
});
let mockUI: unknown[] = [];
let mockError: unknown;
let mockPending = false;
const MockUIContext = createContext<unknown[]>([]);
jest.mock("@assistant-ui/react-langchain", () => ({
  ...jest.requireActual("@assistant-ui/react-langchain"),
  useLangChainState: () => useContext(MockUIContext),
  useLangChainError: () => mockError,
  useLangChainStream: () => ({ threadId }),
  useLangChainInterrupts: () =>
    mockPending ? [{ id: "pending", value: {} }] : [],
}));
jest.mock("@/components/assistant-ui/elements/thread.aui", () => ({
  AssistantMessageShell: ({ children }: React.PropsWithChildren) => (
    <MessagePrimitive.Root>{children}</MessagePrimitive.Root>
  ),
}));
function records(...values: unknown[]) {
  mockUI = values.map((props, index) => ({
    type: "ui",
    id: String(index),
    name: "run_activity",
    props,
  }));
}
function message(
  id: string,
  texts: string[],
  owners: string[] = texts.map(() => id),
): ThreadAssistantMessage {
  const msg = fromThreadMessageLike(
    {
      id,
      role: "assistant",
      content: texts.map((text) => ({ type: "text", text })),
    },
    id,
    { type: "complete", reason: "stop" },
  );
  bindExternalStoreMessage(
    msg,
    [...new Set(owners)].map((id) => ({ id, type: "ai" })),
  );
  msg.content.forEach((part, index) =>
    bindExternalStoreMessage(part, { id: owners[index], type: "ai" }),
  );
  if (msg.role !== "assistant") throw new Error("fixture requires AI message");
  return msg;
}
const contentComponents: PartComponents = {
  Text: ({ text }) => <p>{text}</p>,
  Reasoning: ({ text }) => <p>{text}</p>,
};
const Disclosure = createContext<RunActivityDisclosure | undefined>(undefined);
const Options = createContext({
  owners: new Set<string>() as ReadonlySet<string>,
});
function Root() {
  const options = useContext(Options);
  return (
    <RootAssistantMessage
      disclosure={useContext(Disclosure)!}
      contentComponents={contentComponents}
      externallyOwnedToolCallIds={options.owners}
    />
  );
}
function Scope({
  messages = [],
  running = false,
  openControl = false,
  factsOnly = false,
  owners = new Set<string>(),
}: {
  messages?: ThreadMessage[];
  running?: boolean;
  openControl?: boolean;
  factsOnly?: boolean;
  owners?: ReadonlySet<string>;
}) {
  const runtime = useExternalStoreRuntime({
    messages,
    isRunning: running,
    onNew: async () => {},
    onAddToolResult: async () => {},
  });
  const disclosure = useRunActivityDisclosure();
  return (
    <Options.Provider value={{ owners }}>
      <MockUIContext.Provider value={mockUI}>
        <Disclosure.Provider value={disclosure}>
          <AssistantRuntimeProvider runtime={runtime}>
            <RunActivityFactsProvider>
              {openControl && (
                <button
                  onClick={() =>
                    disclosure.setOpen(
                      JSON.stringify([threadId, "admission", logicalRunId]),
                      true,
                    )
                  }
                >
                  fixture choose open
                </button>
              )}
              {!factsOnly && (
                <ThreadPrimitive.Messages components={{ Message: Root }} />
              )}
              <RunActivityHost disclosure={disclosure}>
                <p>composer outside</p>
              </RunActivityHost>
            </RunActivityFactsProvider>
          </AssistantRuntimeProvider>
        </Disclosure.Provider>
      </MockUIContext.Provider>
    </Options.Provider>
  );
}
beforeEach(() => {
  jest.mocked(parseRunActivityRecord).mockClear();
  jest.mocked(getSourceMessageIds).mockClear();
  mockUI = [];
  mockError = undefined;
  mockPending = false;
});

describe("authoritative root activity composition", () => {
  it("does not rerender message content for a surrounding UI update with stable presentation inputs", () => {
    const messages = [message("answer", ["stable original answer"])];
    const owners = new Set<string>();
    const view = render(<Scope messages={messages} owners={owners} />);
    const scans = jest.mocked(getSourceMessageIds).mock.calls.length;
    expect(scans).toBeGreaterThan(0);
    view.rerender(<Scope messages={messages} owners={owners} openControl />);
    expect(getSourceMessageIds).toHaveBeenCalledTimes(scans);
    expect(screen.getByText("stable original answer")).toBeVisible();
  });
  it("updates run attention without rerendering unchanged message content", () => {
    records(summary, source("answer", "answer"));
    const messages = [message("answer", ["unchanged original answer"])];
    const owners = new Set<string>();
    const view = render(<Scope messages={messages} owners={owners} />);
    const scans = jest.mocked(getSourceMessageIds).mock.calls.length;
    mockPending = true;
    view.rerender(<Scope messages={messages} owners={owners} />);
    expect(
      document.querySelector('[data-slot="run-activity"]'),
    ).toHaveAttribute("data-status", "requires-action");
    expect(getSourceMessageIds).toHaveBeenCalledTimes(scans);
  });
  it("parses shared records once for multiple messages and preserves them across disclosure updates", async () => {
    records(summary, source("process"), source("answer", "answer"));
    render(
      <Scope
        messages={[
          message("process", ["process text"]),
          message("answer", ["answer text"]),
          message("legacy", ["legacy text"]),
        ]}
        openControl
      />,
    );
    expect(parseRunActivityRecord).toHaveBeenCalledTimes(3);
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "fixture choose open" }));
    expect(screen.getByText("process text")).toBeVisible();
    expect(parseRunActivityRecord).toHaveBeenCalledTimes(3);
  });
  it("does not rescan source ownership when unrelated surrounding UI rerenders", () => {
    records(summary, source("answer", "answer"));
    const messages = [message("answer", ["stable transcript"])];
    const view = render(<Scope messages={messages} factsOnly />);
    const calls = jest.mocked(getSourceMessageIds).mock.calls.length;
    expect(calls).toBeGreaterThan(0);
    view.rerender(<Scope messages={messages} factsOnly openControl />);
    expect(parseRunActivityRecord).toHaveBeenCalledTimes(2);
    expect(getSourceMessageIds).toHaveBeenCalledTimes(calls);
  });
  it("refreshes activity entries when streamed original content arrives", async () => {
    records(summary, source("process"));
    const view = render(
      <Scope messages={[message("process", [])]} running openControl />,
    );
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "fixture choose open" }));
    view.rerender(
      <Scope
        messages={[message("process", ["new streamed content"])]}
        running
        openControl
      />,
    );
    expect(screen.getByText("new streamed content")).toBeVisible();
    expect(parseRunActivityRecord).toHaveBeenCalledTimes(2);
  });
  it("rejects mismatched branch and thread sources and restores valid ownership on branch update", async () => {
    records(
      summary,
      { ...source("process"), branchCheckpointId: "other-branch" },
      {
        ...source("foreign"),
        threadId: "00000000-0000-0000-0000-000000000004",
      },
    );
    const messages = [
      message("process", ["branch content"]),
      message("foreign", ["foreign content"]),
    ];
    const view = render(<Scope messages={messages} />);
    expect(screen.getByText("branch content")).toBeVisible();
    expect(screen.getByText("foreign content")).toBeVisible();
    records(
      { ...summary, branchCheckpointId: "other-branch" },
      { ...source("process"), branchCheckpointId: "other-branch" },
    );
    view.rerender(<Scope messages={messages} />);
    expect(screen.queryByText("branch content")).not.toBeInTheDocument();
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /运行中断/ }));
    expect(screen.getAllByText("branch content")).toHaveLength(1);
    expect(screen.getByText("foreign content")).toBeVisible();
  });
  it("reasoning_commentary_tools_tasks_final_render_each_original_leaf_once", async () => {
    records(summary, source("process"), source("answer", "answer"));
    const process = message("process", ["public process"]);
    const processWithParts: ThreadMessage = {
      ...process,
      content: [
        ...process.content,
        { type: "reasoning", text: "public thought" },
        {
          type: "tool-call",
          toolCallId: "ordinary",
          toolName: "inspect",
          args: {},
          argsText: "{}",
          result: "ordinary result",
        },
        {
          type: "tool-call",
          toolCallId: "delegated",
          toolName: "task",
          args: { description: "independent task" },
          argsText: "{}",
          messages: [message("child", ["original child"])],
          result: "checked child result",
        },
        { type: "data", name: "run_activity", data: source("process") },
      ],
    };
    render(
      <Scope
        messages={[processWithParts, message("answer", ["final answer"])]}
        running
      />,
    );
    expect(screen.getByText("final answer")).toBeVisible();
    expect(screen.queryByText("public process")).not.toBeInTheDocument();
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /正在运行/ }));
    expect(screen.getAllByText("public process")).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: /Reasoning/ }));
    expect(screen.getAllByText("public thought")).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: /1 tool call/ }));
    await user.click(screen.getByRole("button", { name: /inspect/ }));
    expect(screen.getAllByText("ordinary result")).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: /independent task/ }));
    expect(screen.getAllByText("original child")).toHaveLength(1);
    expect(screen.getAllByText("checked child result")).toHaveLength(1);
    expect(
      document.querySelectorAll('[data-slot="run-activity"]'),
    ).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: /1 task done/ }));
    expect(
      screen
        .getByRole("list", { name: "Tasks" })
        .closest('[data-slot="run-activity"]'),
    ).toBeNull();
    expect(
      within(screen.getByRole("list", { name: "Tasks" })).queryByText(
        "original child",
      ),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByText(/schemaVersion|classification|logicalRunId/),
    ).not.toBeInTheDocument();
  });
  it("merged_sources_never_classify_by_equal_text", async () => {
    records(
      { ...summary, terminal: "complete", terminalAt: "2026-10-10T00:00:02Z" },
      source("process"),
      source("answer", "answer"),
    );
    render(
      <Scope
        messages={[
          message(
            "joined",
            ["same original", "same original"],
            ["process", "answer"],
          ),
        ]}
      />,
    );
    expect(screen.getAllByText("same original")).toHaveLength(1);
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /已完成/ }));
    expect(screen.getAllByText("same original")).toHaveLength(2);
  });
  it("unclassified_can_move_to_history_after_authoritative_classification", async () => {
    records(summary);
    const unclassified = message("process", ["temporarily visible"]);
    const view = render(<Scope messages={[unclassified]} running />);
    expect(screen.getByText("temporarily visible")).toBeVisible();
    records(summary, source("process"));
    view.rerender(<Scope messages={[unclassified]} running />);
    expect(screen.queryByText("temporarily visible")).not.toBeInTheDocument();
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /正在运行/ }));
    expect(screen.getAllByText("temporarily visible")).toHaveLength(1);
  });
  it("first_ai_failure_has_no_fake_message", () => {
    records(summary);
    mockError = new Error("safe fixture failure");
    render(<Scope />);
    expect(document.querySelector("[data-message-id]")).toBeNull();
    expect(
      document.querySelector('[data-slot="run-activity"]'),
    ).toHaveAttribute("data-status", "incomplete");
    expect(screen.getAllByText("运行中断")[0]).toBeVisible();
  });
  it("managed_missing_terminal_is_incomplete", () => {
    records(summary, source("answer", "answer"));
    render(<Scope messages={[message("answer", ["actual response"])]} />);
    expect(
      document.querySelector('[data-slot="run-activity"]'),
    ).toHaveAttribute("data-status", "incomplete");
    expect(screen.queryByText("已完成")).not.toBeInTheDocument();
    expect(screen.getByText("actual response")).toBeVisible();
  });
  it("open choice survives stream completion and initial host transfer", async () => {
    records(summary);
    const view = render(<Scope running openControl />);
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: "fixture choose open" }));
    records(summary, source("process"));
    view.rerender(
      <Scope
        messages={[message("process", ["streaming process"])]}
        running
        openControl
      />,
    );
    expect(screen.getByText("streaming process")).toBeVisible();
    records(
      { ...summary, terminal: "complete", terminalAt: "2026-10-10T00:00:03Z" },
      source("process"),
      source("answer", "answer"),
    );
    view.rerender(
      <Scope
        messages={[
          message("process", ["streaming process"]),
          message("answer", ["finished"]),
        ]}
        openControl
      />,
    );
    expect(screen.getByText("streaming process")).toBeVisible();
    expect(screen.getByRole("button", { name: /已完成/ })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    expect(screen.getByText("finished")).toBeVisible();
  });
  it("attention stays outside and can later enter history after authoritative reclassification", () => {
    records(summary, source("notice", "attention"));
    const view = render(
      <Scope messages={[message("notice", ["real pending notice"])]} running />,
    );
    expect(screen.getByText("real pending notice")).toBeVisible();
    records(summary, source("notice", "commentary"));
    view.rerender(
      <Scope messages={[message("notice", ["real pending notice"])]} running />,
    );
    expect(screen.queryByText("real pending notice")).not.toBeInTheDocument();
  });
  it("legacy content has no manufactured run timing or terminal", () => {
    render(<Scope messages={[message("old", ["readable old response"])]} />);
    expect(screen.getByText("readable old response")).toBeVisible();
    expect(document.querySelector('[data-slot="run-activity"]')).toBeNull();
    expect(screen.queryByText(/\d+\.\d+s/)).not.toBeInTheDocument();
  });
  it("root tool approval is omitted only for its actual external owner or read-only history", async () => {
    const pending = fromThreadMessageLike(
      {
        id: "pending",
        role: "assistant",
        content: [
          {
            type: "tool-call",
            toolName: "inspect",
            toolCallId: "pending-call",
            args: {},
            argsText: "{}",
            approval: { id: "request", prompt: "actual root approval" },
          },
        ],
      },
      "pending",
      { type: "requires-action", reason: "tool-calls" },
    );
    const view = render(<Scope messages={[pending]} />);
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /1 tool call/ }));
    expect(
      screen.getByRole("button", { name: /Allow|Approve|Accept|Continue/i }),
    ).toBeVisible();
    view.rerender(
      <Scope messages={[pending]} owners={new Set(["pending-call"])} />,
    );
    expect(
      screen.queryByRole("button", { name: /Allow|Approve|Accept|Continue/i }),
    ).not.toBeInTheDocument();
  });
});
