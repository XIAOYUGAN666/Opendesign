import { createContext, useContext } from "react";
import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AssistantRuntimeProvider,
  MessagePrimitive,
  ThreadPrimitive,
  bindExternalStoreMessage,
  fromThreadMessageLike,
  useExternalStoreRuntime,
  useAuiState,
  type ThreadMessage,
  type ThreadAssistantMessage,
} from "@assistant-ui/react";
import {
  RootAssistantMessage,
  RootUserMessage,
  RunActivityFactsProvider,
  RunActivityHost,
  useRunActivityDisclosure,
  type ActivityScopeInput,
  type RunActivityDisclosure,
} from "@/features/chat/components/run-activity-presentation";
import type { PartComponents } from "@/features/chat/components/task-presentation";
import {
  getSourceMessageIds,
  parseRunActivityRecord,
} from "@/features/chat/run-activity-contract";

jest.mock("@/features/chat/run-activity-contract", () => ({
  ...jest.requireActual("@/features/chat/run-activity-contract"),
  getSourceMessageIds: jest.fn(
    jest.requireActual("@/features/chat/run-activity-contract")
      .getSourceMessageIds,
  ),
  parseRunActivityRecord: jest.fn(
    jest.requireActual("@/features/chat/run-activity-contract")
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
let mockPaused = false;
let mockStreamLoading = false;
const MockUIContext = createContext<unknown[]>([]);
jest.mock("@/features/chat/components/task-presentation", () => ({
  ...jest.requireActual("@/features/chat/components/task-presentation"),
  useTaskIndex: () => ({ paused: mockPaused }),
}));
jest.mock("@assistant-ui/react-langchain", () => ({
  ...jest.requireActual("@assistant-ui/react-langchain"),
  useLangChainState: () => useContext(MockUIContext),
  useLangChainError: () => mockError,
  useLangChainStream: () => ({ threadId, isLoading: mockStreamLoading }),
  useLangChainInterrupts: () =>
    mockPending ? [{ id: "pending", value: {} }] : [],
}));
jest.mock("@/components/assistant-ui/elements/thread.aui", () => ({
  AssistantMessageShell: ({ children }: React.PropsWithChildren) => (
    <MessagePrimitive.Root>{children}</MessagePrimitive.Root>
  ),
  UserMessage: () => (
    <MessagePrimitive.Root>
      <p>submitted user</p>
    </MessagePrimitive.Root>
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
  const role = useAuiState((state) => state.message.role);
  const disclosure = useContext(Disclosure)!;
  if (role === "user")
    return (
      <RootUserMessage
        disclosure={disclosure}
        contentComponents={contentComponents}
      />
    );
  return (
    <RootAssistantMessage
      disclosure={disclosure}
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
  input,
}: {
  messages?: ThreadMessage[];
  running?: boolean;
  openControl?: boolean;
  factsOnly?: boolean;
  owners?: ReadonlySet<string>;
  input?: ActivityScopeInput;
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
            <RunActivityFactsProvider input={input}>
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
  mockStreamLoading = false;
});

it("shows the child task's elapsed time before its answer and freezes it at completion", () => {
  jest.useFakeTimers({ now: new Date("2026-10-10T00:00:02Z") });
  const messages = [
    fromThreadMessageLike({ role: "user", content: "child task" }, "child", {
      type: "complete",
      reason: "stop",
    }),
    message("result", ["child answer"]),
  ];
  const input: ActivityScopeInput = {
    threadId,
    taskToolCallId: null,
    ui: [],
    isRunning: true,
    isLoading: false,
    pending: false,
    error: undefined,
    delegatedTask: {
      status: "running",
      startedAt: summary.startedAt,
      finishedAt: null,
    },
  };
  try {
    const view = render(<Scope input={input} messages={messages} />);
    const activity = view.container.querySelector('[data-slot="run-activity"]');
    expect(activity).toHaveTextContent("已处理 2秒");
    expect(
      activity?.compareDocumentPosition(screen.getByText("child answer")),
    ).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    act(() => jest.advanceTimersByTime(1000));
    expect(activity).toHaveTextContent("已处理 3秒");
    view.rerender(
      <Scope
        messages={messages}
        input={{
          ...input,
          isRunning: false,
          delegatedTask: {
            status: "completed",
            startedAt: summary.startedAt,
            finishedAt: "2026-10-10T00:00:04Z",
          },
        }}
      />,
    );
    act(() => jest.advanceTimersByTime(5000));
    expect(activity).toHaveTextContent("用时 4秒");
    expect(
      view.container.querySelectorAll('[data-slot="run-activity"]'),
    ).toHaveLength(1);
  } finally {
    jest.useRealTimers();
  }
});

it("places the report timestamp after the exact child answer before a later instruction", () => {
  const time = "2026-10-10T00:00:04Z";
  const later = fromThreadMessageLike(
    { role: "user", content: "Later follow-up" },
    "later",
    {
      type: "complete",
      reason: "stop",
    },
  );
  const messages = [
    message("result", ["Checked table"]),
    later,
    message("latest", ["Doing the next check"]),
  ];
  const input: ActivityScopeInput = {
    threadId,
    taskToolCallId: null,
    ui: [],
    isRunning: true,
    isLoading: false,
    pending: false,
    error: undefined,
  };
  const view = render(<Scope input={input} messages={messages} />);
  expect(
    screen.queryByRole("list", { name: "子智能体回传" }),
  ).not.toBeInTheDocument();
  view.rerender(
    <Scope
      input={{ ...input, delegatedReports: [{ time, messageId: "result" }] }}
      messages={messages}
    />,
  );
  const report = screen.getByRole("list", { name: "子智能体回传" });
  expect(report.querySelector("time")).not.toBeInTheDocument();
  expect(
    screen.getByRole("listitem", { name: "子智能体向主智能体返回结果" }),
  ).toBeInTheDocument();
  expect(
    screen.getByText("Checked table").compareDocumentPosition(report),
  ).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
  expect(
    report.compareDocumentPosition(
      view.container.querySelector('[data-message-id="later"]')!,
    ),
  ).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
});

describe("authoritative root activity composition", () => {
  it("keeps an unclassified cancelled draft in the process rather than presenting it as a final answer", async () => {
    const user = fromThreadMessageLike(
      { id: "draft-user", role: "user", content: "go" },
      "draft-user",
      { type: "complete", reason: "stop" },
    );
    const draft = {
      ...message("unclassified-draft", ["unfinished response"]),
      status: { type: "incomplete" as const, reason: "cancelled" as const },
    };
    records({ ...summary, userMessageId: user.id });
    render(<Scope messages={[user, draft]} />);
    expect(screen.queryByText("unfinished response")).not.toBeInTheDocument();
    const activity = document.querySelector('[data-slot="run-activity"]')!;
    expect(activity).toHaveAttribute("data-status", "cancelled");
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /已停止/ }));
    expect(
      within(activity as HTMLElement).getByText("unfinished response"),
    ).toBeVisible();
  });
  it("shows only the selected run for a regenerated user message", () => {
    const user = fromThreadMessageLike(
      { id: "same-user", role: "user", content: "go" },
      "same-user",
      { type: "complete", reason: "stop" },
    );
    records(
      { ...summary, userMessageId: user.id },
      {
        ...summary,
        logicalRunId: "00000000-0000-0000-0000-000000000005",
        userMessageId: user.id,
      },
    );
    render(<Scope messages={[user]} running />);
    expect(
      document.querySelectorAll('[data-slot="run-activity"]'),
    ).toHaveLength(1);
  });
  it("shows immediate processing below the submitted user before server admission and keeps that location through completion", async () => {
    const user = fromThreadMessageLike(
      {
        id: "submitted-user",
        role: "user",
        content: [{ type: "text", text: "go" }],
        createdAt: new Date(),
      },
      "submitted-user",
      { type: "complete", reason: "stop" },
    );
    const view = render(<Scope messages={[user]} running />);
    const activity = () =>
      document.querySelector('[data-slot="run-activity"]')!;
    expect(activity()).toHaveTextContent("正在思考");
    expect(activity().querySelector(".shimmer")).not.toBeNull();
    expect(activity()).not.toHaveTextContent(/已处理|\d+秒/);
    expect(activity().previousElementSibling).toHaveTextContent(
      "submitted user",
    );
    expect(within(activity() as HTMLElement).queryByRole("button")).toBeNull();
    records({ ...summary, userMessageId: user.id }, source("process"));
    view.rerender(
      <Scope messages={[user, message("process", ["visible work"])]} running />,
    );
    expect(
      within(activity() as HTMLElement).getByText("visible work"),
    ).toBeVisible();
    expect(activity().previousElementSibling).toHaveTextContent(
      "submitted user",
    );
    expect(screen.getByText("visible work")).toBeVisible();
    expect(
      within(activity() as HTMLElement).queryByRole("button", {
        name: /已处理/,
      }),
    ).toBeNull();
    mockPending = true;
    view.rerender(
      <Scope messages={[user, message("process", ["visible work"])]} />,
    );
    expect(activity()).toHaveAttribute("data-status", "requires-action");
    expect(screen.getByText("visible work")).toBeVisible();
    mockPending = false;
    records(
      {
        ...summary,
        userMessageId: user.id,
        terminal: "complete",
        terminalAt: "2026-10-10T00:00:03Z",
      },
      source("process"),
      source("answer", "answer"),
    );
    view.rerender(
      <Scope
        messages={[
          user,
          message("process", ["visible work"]),
          message("answer", ["final answer"]),
        ]}
      />,
    );
    expect(activity().previousElementSibling).toHaveTextContent(
      "submitted user",
    );
    const trigger = within(activity() as HTMLElement).getByRole("button", {
      name: /用时.*3秒/,
    });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("visible work")).not.toBeInTheDocument();
    expect(screen.getByText("final answer")).toBeVisible();
    await userEvent.setup().click(trigger);
    expect(screen.getByText("visible work")).toBeVisible();
  });

  it("waits for the server clock before showing elapsed time", () => {
    jest.useFakeTimers();
    try {
      jest.setSystemTime(new Date("2026-10-10T00:00:00Z"));
      const user = fromThreadMessageLike(
        {
          id: "timed-user",
          role: "user",
          content: "go",
          createdAt: new Date(),
        },
        "timed-user",
        { type: "complete", reason: "stop" },
      );
      const view = render(<Scope messages={[user]} running />);
      act(() => jest.advanceTimersByTime(2000));
      const activity = () =>
        document.querySelector('[data-slot="run-activity"]')!;
      expect(activity()).toHaveTextContent("正在思考");
      expect(activity()).not.toHaveTextContent(/\d+秒/);
      records({
        ...summary,
        startedAt: "2026-10-10T00:00:02Z",
        userMessageId: user.id,
      });
      view.rerender(<Scope messages={[user]} running />);
      expect(activity()).toHaveTextContent(/已处理.*0秒/);
      act(() => jest.advanceTimersByTime(1000));
      expect(activity()).toHaveTextContent(/已处理.*1秒/);
    } finally {
      jest.useRealTimers();
    }
  });

  it("folds the process as the answer starts streaming, before classification or completion", async () => {
    const user = fromThreadMessageLike(
      { id: "stream-user", role: "user", content: "go" },
      "stream-user",
      { type: "complete", reason: "stop" },
    );
    records({ ...summary, userMessageId: user.id }, source("process"));
    const process = message("process", ["earlier work"]);
    const view = render(<Scope messages={[user, process]} running />);
    const activity = () =>
      document.querySelector('[data-slot="run-activity"]')! as HTMLElement;
    expect(within(activity()).getByText("earlier work")).toBeVisible();
    view.rerender(
      <Scope
        messages={[user, process, message("live-answer", ["first fragment"])]}
        running
      />,
    );
    const trigger = within(activity()).getByRole("button", { name: /已处理/ });
    expect(activity()).toHaveAttribute("data-status", "answering");
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("earlier work")).not.toBeInTheDocument();
    expect(screen.getByText("first fragment")).toBeVisible();
    expect(
      screen.getByText("first fragment").closest('[data-slot="run-activity"]'),
    ).toBeNull();
    view.rerender(
      <Scope
        messages={[
          user,
          process,
          message("live-answer", ["first fragment plus second"]),
        ]}
        running
      />,
    );
    expect(screen.getByText("first fragment plus second")).toBeVisible();
    expect(
      within(activity()).getByRole("button", { name: /已处理/ }),
    ).toHaveAttribute("aria-expanded", "false");
    records(
      { ...summary, userMessageId: user.id },
      source("process"),
      source("live-answer", "answer"),
    );
    view.rerender(
      <Scope
        messages={[
          user,
          process,
          message("live-answer", ["first fragment plus second"]),
        ]}
        running
      />,
    );
    expect(screen.getByText("first fragment plus second")).toBeVisible();
    expect(activity()).toHaveAttribute("data-status", "answering");
    records(
      {
        ...summary,
        userMessageId: user.id,
        terminal: "complete",
        terminalAt: "2026-10-10T00:00:03Z",
      },
      source("process"),
      source("live-answer", "answer"),
    );
    view.rerender(
      <Scope
        messages={[
          user,
          process,
          message("live-answer", ["first fragment plus second"]),
        ]}
      />,
    );
    expect(activity()).toHaveAttribute("data-status", "complete");
    expect(
      within(activity()).getByRole("button", { name: /用时/ }),
    ).toHaveAttribute("aria-expanded", "false");
    expect(screen.getByText("first fragment plus second")).toBeVisible();
  });

  it("returns provisional text to the open process if the same model response calls a tool", () => {
    const user = fromThreadMessageLike(
      { id: "tool-user", role: "user", content: "go" },
      "tool-user",
      { type: "complete", reason: "stop" },
    );
    records({ ...summary, userMessageId: user.id }, source("process"));
    const process = message("process", ["earlier work"]);
    const draft = message("provisional", ["checking another tool"]);
    const view = render(<Scope messages={[user, process, draft]} running />);
    expect(
      screen
        .getByText("checking another tool")
        .closest('[data-slot="run-activity"]'),
    ).toBeNull();
    const toolPart = {
      type: "tool-call" as const,
      toolCallId: "check",
      toolName: "inspect",
      args: {},
      argsText: "{}",
    };
    bindExternalStoreMessage(toolPart, { id: "provisional", type: "ai" });
    const withTool = {
      ...draft,
      content: [...draft.content, toolPart],
    } as ThreadMessage;
    bindExternalStoreMessage(withTool, [{ id: "provisional", type: "ai" }]);
    view.rerender(<Scope messages={[user, process, withTool]} running />);
    const activity = document.querySelector(
      '[data-slot="run-activity"]',
    )! as HTMLElement;
    expect(activity).toHaveAttribute("data-status", "running");
    expect(within(activity).getByText("checking another tool")).toBeVisible();
    expect(within(activity).getByText("earlier work")).toBeVisible();
  });

  it("routes a streamed answer by its original source when the runtime merges it with earlier activity", () => {
    const user = fromThreadMessageLike(
      { id: "merged-user", role: "user", content: "go" },
      "merged-user",
      { type: "complete", reason: "stop" },
    );
    records({ ...summary, userMessageId: user.id }, source("process"));
    const merged = message(
      "merged-message",
      ["earlier work", "streamed fragment"],
      ["process", "live-answer"],
    );
    render(<Scope messages={[user, merged]} running />);
    const activity = document.querySelector(
      '[data-slot="run-activity"]',
    )! as HTMLElement;
    expect(activity).toHaveAttribute("data-status", "answering");
    expect(
      within(activity).getByRole("button", { name: /已处理/ }),
    ).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("earlier work")).not.toBeInTheDocument();
    expect(
      screen
        .getByText("streamed fragment")
        .closest('[data-slot="run-activity"]'),
    ).toBeNull();
  });

  it("keeps the stream active while the runtime running flag briefly lags", () => {
    const user = fromThreadMessageLike(
      { id: "loading-user", role: "user", content: "go" },
      "loading-user",
      { type: "complete", reason: "stop" },
    );
    records({ ...summary, userMessageId: user.id }, source("process"));
    mockStreamLoading = true;
    render(
      <Scope
        messages={[
          user,
          message("process", ["earlier work"]),
          message("answer", ["live text"]),
        ]}
      />,
    );
    const activity = document.querySelector('[data-slot="run-activity"]')!;
    expect(activity).toHaveAttribute("data-status", "answering");
    expect(screen.getByText("live text")).toBeVisible();
    expect(screen.queryByText("状态待确认")).not.toBeInTheDocument();
  });

  it("keeps the elapsed time and final answer visible without an end record", () => {
    jest.useFakeTimers();
    try {
      jest.setSystemTime(new Date(summary.startedAt));
      const user = fromThreadMessageLike(
        { id: "finished-user", role: "user", content: "go" },
        "finished-user",
        { type: "complete", reason: "stop" },
      );
      const process = message("process", ["earlier work"]);
      const answer = message("answer", ["visible final response"]);
      records(
        { ...summary, userMessageId: user.id },
        source("process"),
        source("answer", "answer"),
      );
      const view = render(<Scope messages={[user, process, answer]} running />);
      act(() => jest.advanceTimersByTime(4000));
      view.rerender(<Scope messages={[user, process, answer]} />);
      const activity = document.querySelector(
        '[data-slot="run-activity"]',
      )! as HTMLElement;
      expect(activity).toHaveAttribute("data-status", "incomplete");
      expect(
        within(activity).getByRole("button", { name: /用时.*4秒/ }),
      ).toHaveAttribute("aria-expanded", "false");
      expect(screen.getByText("visible final response")).toBeVisible();
      expect(screen.queryByText("状态待确认")).not.toBeInTheDocument();
      records(
        {
          ...summary,
          userMessageId: user.id,
          terminal: "complete",
          terminalAt: "2026-10-10T00:00:05Z",
        },
        source("process"),
        source("answer", "answer"),
      );
      view.rerender(<Scope messages={[user, process, answer]} />);
      expect(activity).toHaveAttribute("data-status", "complete");
      expect(
        within(activity).getByRole("button", { name: /用时.*5秒/ }),
      ).toHaveAttribute("aria-expanded", "false");
      expect(screen.getByText("visible final response")).toBeVisible();
    } finally {
      jest.useRealTimers();
    }
  });

  it("uses the official runtime's observed finish time when the server end record is absent", () => {
    const observed = message("answer", ["actual response"]);
    const answer = {
      ...observed,
      metadata: {
        ...observed.metadata,
        timing: {
          streamStartTime: Date.parse("2026-10-10T00:00:01Z"),
          totalStreamTime: 3000,
          totalChunks: 2,
          toolCallCount: 0,
        },
      },
    } as ThreadAssistantMessage;
    bindExternalStoreMessage(answer, [{ id: "answer", type: "ai" }]);
    records(summary, source("answer", "answer"));
    render(<Scope messages={[answer]} />);
    const activity = document.querySelector('[data-slot="run-activity"]')!;
    expect(activity).toHaveTextContent(/用时.*4秒/);
    expect(activity).not.toHaveTextContent("状态待确认");
    expect(screen.getByText("actual response")).toBeVisible();
  });

  it("does not borrow another source's timing when the runtime merges messages", () => {
    const merged = message(
      "merged",
      ["earlier work", "actual response"],
      ["process", "answer"],
    );
    const staleTiming = {
      streamStartTime: Date.parse("2026-10-10T00:00:00Z"),
      totalStreamTime: 40000,
      totalChunks: 2,
      toolCallCount: 0,
    };
    const stale = {
      ...merged,
      metadata: { ...merged.metadata, timing: staleTiming },
    } as ThreadAssistantMessage;
    records(summary, source("process"), source("answer", "answer"));
    const view = render(<Scope messages={[stale]} />);
    const activity = () =>
      document.querySelector('[data-slot="run-activity"]')!;
    expect(activity()).toHaveTextContent(/用时.*—/);
    const answerPart = { type: "text" as const, text: "actual response" };
    bindExternalStoreMessage(answerPart, {
      id: "answer",
      role: "assistant",
      metadata: {
        timing: {
          streamStartTime: Date.parse("2026-10-10T00:00:01Z"),
          totalStreamTime: 3000,
          totalChunks: 2,
          toolCallCount: 0,
        },
      },
    });
    view.rerender(
      <Scope
        messages={[{ ...stale, content: [stale.content[0]!, answerPart] }]}
      />,
    );
    expect(activity()).toHaveTextContent(/用时.*4秒/);
  });

  it("does not attach old run facts to the next pending user turn", () => {
    const oldUser = fromThreadMessageLike(
      { id: "old-user", role: "user", content: "old" },
      "old-user",
      { type: "complete", reason: "stop" },
    );
    const nextUser = fromThreadMessageLike(
      { id: "next-user", role: "user", content: "next", createdAt: new Date() },
      "next-user",
      { type: "complete", reason: "stop" },
    );
    records(
      {
        ...summary,
        userMessageId: oldUser.id,
        terminal: "complete",
        terminalAt: "2026-10-10T00:00:03Z",
      },
      source("answer", "answer"),
    );
    render(
      <Scope
        messages={[oldUser, message("answer", ["old answer"]), nextUser]}
        running
      />,
    );
    const activities = document.querySelectorAll('[data-slot="run-activity"]');
    expect(activities).toHaveLength(2);
    expect(activities[0]).toHaveAttribute("data-status", "complete");
    expect(activities[1]).toHaveAttribute("data-status", "thinking");
    expect(activities[1]).toHaveTextContent("正在思考");
  });
  it("does not restart an unconfirmed previous run when a new user sends", () => {
    const oldUser = fromThreadMessageLike(
      { id: "old-user", role: "user", content: "old" },
      "old-user",
      { type: "complete", reason: "stop" },
    );
    const nextUser = fromThreadMessageLike(
      { id: "next-user", role: "user", content: "next", createdAt: new Date() },
      "next-user",
      { type: "complete", reason: "stop" },
    );
    records({ ...summary, userMessageId: oldUser.id }, source("old-process"));
    render(
      <Scope
        messages={[oldUser, message("old-process", ["old work"]), nextUser]}
        running
      />,
    );
    const activities = document.querySelectorAll('[data-slot="run-activity"]');
    expect(activities).toHaveLength(2);
    expect(activities[0]).toHaveAttribute("data-status", "incomplete");
    expect(activities[1]).toHaveAttribute("data-status", "thinking");
  });
  it("does not render a stale user association near the composer", () => {
    records({ ...summary, userMessageId: "not-on-this-branch" });
    render(<Scope />);
    expect(document.querySelector('[data-slot="run-activity"]')).toBeNull();
  });
  it("uses the actual runtime cancellation status without claiming persisted completion", () => {
    records(summary, source("cancelled-message"));
    const cancelled = {
      ...message("cancelled-message", ["partial original work"]),
      status: { type: "incomplete" as const, reason: "cancelled" as const },
    };
    render(<Scope messages={[cancelled]} />);
    expect(
      document.querySelector('[data-slot="run-activity"]'),
    ).toHaveAttribute("data-status", "cancelled");
  });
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
    await userEvent.setup().click(screen.getByRole("button", { name: /用时/ }));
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
    const user = userEvent.setup();
    expect(screen.getByText("public process")).toBeVisible();
    expect(screen.getAllByText("public process")).toHaveLength(1);
    await user.click(
      screen.getByRole("button", { name: /使用了工具.*1 个工具/ }),
    );
    await user.click(screen.getByRole("button", { name: /已思考/ }));
    expect(screen.getAllByText("public thought")).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: /inspect/ }));
    expect(screen.getAllByText("ordinary result")).toHaveLength(1);
    const task = screen.getByRole("button", { name: "子智能体" });
    expect(screen.queryByText("independent task")).not.toBeInTheDocument();
    const tools = screen.getByRole("button", { name: /使用了工具.*1 个工具/ });
    expect(task).toBeVisible();
    expect(task.closest('[data-slot="run-activity"]')).toBe(
      tools.closest('[data-slot="run-activity"]'),
    );
    expect(task.closest('[data-slot="tool-group-root"]')).not.toBe(
      tools.closest('[data-slot="tool-group-root"]'),
    );
    expect(task.closest("li")?.parentElement).toBe(
      tools.closest("li")?.parentElement,
    );
    expect(screen.queryByText("original child")).not.toBeInTheDocument();
    expect(screen.queryByText("checked child result")).not.toBeInTheDocument();
    expect(
      screen.queryByRole("list", { name: "Tasks" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByText(/schemaVersion|classification|logicalRunId/),
    ).not.toBeInTheDocument();
  });
  it("groups across original messages and starts a new group after commentary", async () => {
    records(
      summary,
      ...["first", "second", "bridge", "third"].map((id) => source(id)),
    );
    const tool = (id: string): ThreadMessage => ({
      ...message(id, []),
      content: [
        {
          type: "tool-call",
          toolCallId: id,
          toolName: "inspect",
          args: {},
          argsText: "{}",
          result: id,
        },
      ],
    });
    render(
      <Scope
        messages={[
          {
            ...message("first", []),
            content: [{ type: "reasoning", text: "public thought" }],
          },
          tool("second"),
          message("bridge", ["next step"]),
          tool("third"),
        ]}
      />,
    );
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /用时/ }));
    const groups = screen.getAllByRole("button", {
      name: /使用了工具.*1 个工具/,
    });
    expect(groups).toHaveLength(2);
    expect(
      groups[0]!.compareDocumentPosition(screen.getByText("next step")) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(
      screen.getByText("next step").compareDocumentPosition(groups[1]!) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    await user.click(groups[0]!);
    await user.click(screen.getByRole("button", { name: "已思考" }));
    expect(screen.getByText("public thought")).toBeVisible();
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
    await userEvent.setup().click(screen.getByRole("button", { name: /用时/ }));
    expect(screen.getAllByText("same original")).toHaveLength(2);
  });
  it("unclassified_can_move_to_history_after_authoritative_classification", async () => {
    records(summary);
    const unclassified = message("process", ["temporarily visible"]);
    const view = render(<Scope messages={[unclassified]} running />);
    expect(screen.getByText("temporarily visible")).toBeVisible();
    records(summary, source("process"));
    view.rerender(<Scope messages={[unclassified]} running />);
    expect(screen.getByText("temporarily visible")).toBeVisible();
    expect(screen.getAllByText("temporarily visible")).toHaveLength(1);
  });
  it("first_ai_failure_has_no_fake_message", () => {
    records(summary);
    mockError = new Error("safe fixture failure");
    render(<Scope />);
    expect(document.querySelector("[data-message-id]")).toBeNull();
    expect(
      document.querySelector('[data-slot="run-activity"]'),
    ).toHaveAttribute("data-status", "error");
    expect(screen.getAllByText("运行失败")[0]).toBeVisible();
  });
  it("shows confirmed pause instead of an interrupted stream error", () => {
    records(summary);
    mockError = new Error("stream interrupted");
    mockPaused = true;
    try {
      render(<Scope />);
      expect(screen.getByRole("status")).toHaveTextContent("已暂停");
      expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    } finally {
      mockPaused = false;
    }
  });
  it("places an unowned transport error on its actual run, preserving unknown-result guidance without raw details", () => {
    records({ ...summary, userMessageId: "failed-user" });
    mockError = new Error("private provider credential and server path");
    const user = fromThreadMessageLike(
      {
        id: "failed-user",
        role: "user",
        content: "run",
      },
      "failed-user",
      { type: "complete", reason: "stop" },
    );
    render(<Scope messages={[user]} />);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("运行失败。请确认任务状态后再试。");
    expect(alert.closest('[data-slot="run-activity"]')).not.toBeNull();
    expect(alert.closest('[data-slot="tool-fallback-root"]')).toBeNull();
    expect(screen.queryByText(/private provider/)).not.toBeInTheDocument();
    expect(screen.getByText("composer outside")).not.toContainElement(alert);
  });
  it("anchors a failure before any run record to the submitted turn without inventing a tool", () => {
    mockError = new Error("409: leaseExpired");
    const user = fromThreadMessageLike(
      {
        id: "failed-user",
        role: "user",
        content: "run",
      },
      "failed-user",
      { type: "complete", reason: "stop" },
    );
    render(<Scope messages={[user]} />);
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(
      "插件连接已过期。请确认连接和任务状态后再提交。",
    );
    expect(alert.closest('[data-slot="run-activity"]')).not.toBeNull();
    expect(
      document.querySelector('[data-slot="tool-fallback-root"]'),
    ).toBeNull();
  });
  it("keeps two failed tool results at their actual tool-call owners without moving them to the composer", () => {
    const failed = fromThreadMessageLike(
      {
        id: "two-failures",
        role: "assistant",
        content: [
          {
            type: "tool-call",
            toolName: "read_file",
            toolCallId: "read-owner",
            args: {},
            argsText: "{}",
            result: "Read operation unavailable.",
            isError: true,
          },
          {
            type: "tool-call",
            toolName: "execute",
            toolCallId: "execute-owner",
            args: {},
            argsText: "{}",
            result: "Execution result unknown; verify before repeating.",
            isError: true,
          },
        ],
      },
      "two-failures",
      { type: "complete", reason: "stop" },
    );
    render(<Scope messages={[failed]} />);
    const group = screen.getByRole("button", { name: /2 项失败/ });
    expect(group).toHaveAttribute("aria-expanded", "true");
    const triggers = document.querySelectorAll(
      '[data-slot="tool-fallback-trigger"]',
    );
    expect(triggers).toHaveLength(2);
    for (const trigger of triggers)
      expect(trigger).toHaveAttribute("aria-expanded", "true");
    const read = screen
      .getByText("Read operation unavailable.")
      .closest('[data-slot="tool-fallback-root"]')!;
    const execute = screen
      .getByText("Execution result unknown; verify before repeating.")
      .closest('[data-slot="tool-fallback-root"]')!;
    expect(read).not.toBe(execute);
    expect(read).not.toHaveTextContent("Execution result unknown");
    expect(execute).not.toHaveTextContent("Read operation unavailable");
    expect(screen.getAllByText("失败原因：")).toHaveLength(2);
  });
  it("managed_missing_terminal_is_incomplete", () => {
    records(summary, source("answer", "answer"));
    render(<Scope messages={[message("answer", ["actual response"])]} />);
    expect(
      document.querySelector('[data-slot="run-activity"]'),
    ).toHaveAttribute("data-status", "incomplete");
    expect(screen.queryByText("已完成")).not.toBeInTheDocument();
    expect(
      document.querySelector('[data-slot="run-activity"]'),
    ).toHaveTextContent("用时");
    expect(screen.queryByText("状态待确认")).not.toBeInTheDocument();
    expect(screen.getByText("actual response")).toBeVisible();
  });
  it("active process stays open through host transfer and automatically collapses on completion", async () => {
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
    expect(screen.queryByText("streaming process")).not.toBeInTheDocument();
    const trigger = screen.getByRole("button", { name: /用时/ });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(trigger.firstElementChild).toHaveTextContent("用时");
    expect(trigger.lastElementChild?.tagName).toBe("svg");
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
    expect(screen.getByText("real pending notice")).toBeVisible();
  });
  it("legacy content has no manufactured run timing or terminal", () => {
    render(<Scope messages={[message("old", ["readable old response"])]} />);
    expect(screen.getByText("readable old response")).toBeVisible();
    expect(document.querySelector('[data-slot="run-activity"]')).toBeNull();
    expect(screen.queryByText(/\d+\.\d+s/)).not.toBeInTheDocument();
  });
  it("shows a completed root tool error from the official adapter", () => {
    const failedToolMessage = fromThreadMessageLike(
      {
        id: "tool-error",
        role: "assistant",
        content: [
          {
            type: "tool-call",
            toolName: "capture_viewport",
            toolCallId: "capture-call",
            args: {},
            argsText: "{}",
            result: "The MCP provider rejected the image output.",
            isError: true,
          },
        ],
      },
      "tool-error",
      { type: "complete", reason: "stop" },
    );
    render(<Scope messages={[failedToolMessage]} />);
    const failedTool = screen.getByRole("button", {
      name: /capture viewport.*失败/,
    });
    expect(failedTool).toBeVisible();
    expect(failedTool).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("失败原因：")).toBeVisible();
    expect(
      screen.getByText("The MCP provider rejected the image output."),
    ).toBeVisible();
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
    expect(
      screen.getByRole("button", { name: /使用工具.*待审批/ }),
    ).toHaveAttribute("aria-expanded", "true");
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

it("child UI merged into root never reclassifies the root answer", () => {
  records(
    { ...summary, terminal: "complete", terminalAt: "2026-10-10T00:00:03Z" },
    source("root-answer", "answer"),
    {
      ...summary,
      taskToolCallId: "child",
      terminal: "complete",
      terminalAt: "2026-10-10T00:00:03Z",
    },
    { ...source("root-answer", "commentary"), taskToolCallId: "child" },
  );
  render(<Scope messages={[message("root-answer", ["root final answer"])]} />);
  expect(screen.getByText("root final answer")).toBeVisible();
  expect(
    screen.getByText("root final answer").closest('[data-slot="run-activity"]'),
  ).toBeNull();
});

it("a replayed admission snapshot cannot restart a confirmed terminal clock", () => {
  records(
    { ...summary, terminal: "complete", terminalAt: "2026-10-10T00:00:03Z" },
    source("root-answer", "answer"),
    summary,
  );
  render(
    <Scope messages={[message("root-answer", ["confirmed answer"])]} running />,
  );
  expect(document.querySelector('[data-slot="run-activity"]')).toHaveAttribute(
    "data-status",
    "complete",
  );
  expect(screen.getByText("confirmed answer")).toBeVisible();
});
