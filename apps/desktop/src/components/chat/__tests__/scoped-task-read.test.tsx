import { StrictMode, useEffect } from "react";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import {
  AssistantRuntimeProvider,
  useExternalStoreRuntime,
  useAuiState,
  type ThreadMessage,
} from "@assistant-ui/react";
import {
  SidePanelProvider,
  useSidePanel,
  type TaskSelection,
} from "@/components/chat/sidepanel/sidepanel-context";
import {
  TaskPresentationProvider,
  ScopedTaskMessages,
} from "@/components/chat/task-presentation";
const empty: never[] = [];
const mockReadMessages = jest.fn((...args: unknown[]) => {
  void args;
  return empty;
});
const snapshot = {
  id: "a",
  name: "worker",
  namespace: ["official-execution-scope"],
  parentId: null,
  depth: 1,
  status: "complete",
  startedAt: new Date(),
  completedAt: new Date(),
};
const mockAgents = new Map([["a", snapshot]]);
const mockSessionRead = jest.fn().mockResolvedValue(null);
const mockSessionSearch = jest.fn().mockResolvedValue({ items: [] });
const mockStream = {
  client: {
    store: {
      getItem: mockSessionRead,
      searchItems: mockSessionSearch,
    },
  },
  threadId: "remote",
  isLoading: false,
  isThreadLoading: false,
  messages: [{ id: "source-msg", tool_calls: [{ id: "a", name: "task" }] }],
};
jest.mock("@assistant-ui/react-langchain", () => ({
  ...jest.requireActual("@assistant-ui/react-langchain"),
  useLangChainStream: () => mockStream,
  useLangChainSubagents: () => mockAgents,
  useLangChainState: () => empty,
}));
jest.mock("@langchain/react", () => ({
  ...jest.requireActual("@langchain/react"),
  useMessages: (...args: unknown[]) => mockReadMessages(...args),
}));
const selection: TaskSelection = {
  connectionKey: "server",
  threadId: "remote",
  ownerMessageId: "source-msg",
  parentTaskIds: [],
  toolCallId: "a",
};
function MessageProbe() {
  const messages = useAuiState((s) => s.thread.messages);
  return (
    <output aria-label="child transcript">{JSON.stringify(messages)}</output>
  );
}
function Read() {
  const panel = useSidePanel();
  useEffect(() => {
    if (!panel.selection) panel.selectTask(selection);
  }, [panel]);
  return panel.selection ? (
    <ScopedTaskMessages selection={panel.selection}>
      {({ phase, retryRead }) => (
        <>
          <output aria-label="read phase">{phase}</output>
          <MessageProbe />
          <button onClick={retryRead}>Retry read</button>
        </>
      )}
    </ScopedTaskMessages>
  ) : null;
}
function Scope() {
  const runtime = useExternalStoreRuntime<ThreadMessage>({
    messages: empty,
    isRunning: false,
    onNew: async () => {
      throw new Error("must not submit");
    },
  });
  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <SidePanelProvider
        owner={{ connectionKey: "server", threadId: "remote" }}
      >
        <TaskPresentationProvider>
          <Read />
        </TaskPresentationProvider>
      </SidePanelProvider>
    </AssistantRuntimeProvider>
  );
}
test("an empty selector is not successful history; timeout and retry stay read-only", async () => {
  jest.useFakeTimers();
  try {
    render(<Scope />);
    expect(screen.getByLabelText("read phase")).toHaveTextContent("loading");
    await act(async () => {
      await jest.advanceTimersByTimeAsync(15000);
    });
    expect(screen.getByLabelText("read phase")).toHaveTextContent(
      "unconfirmed",
    );
    fireEvent.click(screen.getByRole("button", { name: "Retry read" }));
    expect(screen.getByLabelText("read phase")).toHaveTextContent("loading");
    expect(mockReadMessages.mock.calls.at(-1)?.[1]).toBe(snapshot);
  } finally {
    jest.useRealTimers();
  }
});

test("official scoped useMessages supplies the readonly view", async () => {
  mockReadMessages.mockReturnValue([
    { type: "ai", id: "scoped-final", content: "scoped answer" },
  ] as never[]);
  try {
    render(<Scope />);
    await waitFor(() =>
      expect(screen.getByLabelText("child transcript")).toHaveTextContent(
        "scoped answer",
      ),
    );
    expect(mockReadMessages.mock.calls.at(-1)?.[1]).toBe(snapshot);
  } finally {
    mockReadMessages.mockReturnValue(empty);
  }
});

test("durable transcript restores prompt, tools and answer without a live stream", async () => {
  mockSessionSearch.mockResolvedValueOnce({
    items: [
      {
        value: {
          kind: "summary",
          threadId: "remote",
          toolCallId: "a",
          ownerMessageId: "source-msg",
          logicalRunId: "00000000-0000-0000-0000-000000000001",
          transportRunId: "00000000-0000-0000-0000-000000000001",
          startedAt: "2026-10-28T00:00:00Z",
          terminalAt: "2026-10-28T00:00:19Z",
          terminal: "complete",
        },
      },
    ],
  });
  mockSessionRead.mockResolvedValueOnce({
    value: {
      kind: "transcript",
      logicalRunId: "00000000-0000-0000-0000-000000000001",
      threadId: "remote",
      toolCallId: "a",
      messages: [
        { type: "human", id: "prompt", content: "persisted child prompt" },
        {
          type: "ai",
          id: "call",
          content: "persisted commentary",
          tool_calls: [{ id: "lookup", name: "lookup", args: {} }],
        },
        {
          type: "tool",
          id: "tool-result",
          content: "persisted tool result",
          tool_call_id: "lookup",
        },
        { type: "ai", id: "answer", content: "persisted final answer" },
      ],
    },
  });
  render(<Scope />);
  await waitFor(() =>
    expect(screen.getByLabelText("child transcript")).toHaveTextContent(
      "persisted final answer",
    ),
  );
  expect(screen.getByLabelText("child transcript")).toHaveTextContent(
    "persisted child prompt",
  );
  expect(screen.getByLabelText("child transcript")).toHaveTextContent(
    "persisted tool result",
  );
});

test("an interrupted first Store read retries without settling on partial scoped history", async () => {
  const runId = "00000000-0000-0000-0000-000000000001";
  mockSessionSearch.mockResolvedValueOnce({
    items: [
      {
        value: {
          kind: "summary",
          threadId: "remote",
          logicalRunId: runId,
          transportRunId: runId,
          toolCallId: "a",
          ownerMessageId: "source-msg",
          startedAt: "2026-10-28T00:00:00Z",
          terminal: "complete",
          terminalAt: "2026-10-28T00:00:19Z",
        },
      },
    ],
  });
  mockSessionRead
    .mockRejectedValueOnce(new DOMException("interrupted read", "AbortError"))
    .mockResolvedValueOnce({
      value: {
        kind: "transcript",
        threadId: "remote",
        logicalRunId: runId,
        toolCallId: "a",
        messages: [
          { type: "ai", id: "recovered", content: "complete persisted answer" },
        ],
      },
    });
  render(<Scope />);
  await waitFor(
    () =>
      expect(screen.getByLabelText("child transcript")).toHaveTextContent(
        "complete persisted answer",
      ),
    { timeout: 3000 },
  );
});

test("React effect remounts cannot cancel the next readonly Store request", async () => {
  const runId = "00000000-0000-0000-0000-000000000001";
  mockSessionSearch.mockResolvedValue({
    items: [
      {
        value: {
          kind: "summary",
          threadId: "remote",
          logicalRunId: runId,
          transportRunId: runId,
          toolCallId: "a",
          ownerMessageId: "source-msg",
          startedAt: "2026-10-28T00:00:00Z",
          terminal: "complete",
          terminalAt: "2026-10-28T00:00:19Z",
        },
      },
    ],
  });
  mockSessionRead.mockImplementation(
    (_namespace, _key, options) =>
      new Promise((resolve, reject) => {
        const timer = setTimeout(
          () =>
            resolve({
              value: {
                kind: "transcript",
                threadId: "remote",
                logicalRunId: runId,
                toolCallId: "a",
                messages: [
                  {
                    type: "ai",
                    id: "final",
                    content: "restored after remount",
                  },
                ],
              },
            }),
          10,
        );
        options?.signal?.addEventListener("abort", () => {
          clearTimeout(timer);
          reject(new DOMException("The operation was aborted.", "AbortError"));
        });
      }),
  );
  try {
    render(
      <StrictMode>
        <Scope />
      </StrictMode>,
    );
    await waitFor(() =>
      expect(screen.getByLabelText("child transcript")).toHaveTextContent(
        "restored after remount",
      ),
    );
  } finally {
    mockSessionSearch.mockResolvedValue({ items: [] });
    mockSessionRead.mockReset().mockResolvedValue(null);
  }
});
