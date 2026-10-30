import { useEffect } from "react";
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
const mockReadChannel = jest.fn((...args: unknown[]) => {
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
const mockHistory = jest.fn().mockResolvedValue([]);
const mockStream = {
  client: { threads: { getHistory: mockHistory } },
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
  useChannel: (...args: unknown[]) => mockReadChannel(...args),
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
test("an empty selector is not successful history; timeout and retry stay read-only", () => {
  jest.useFakeTimers();
  try {
    render(<Scope />);
    expect(screen.getByLabelText("read phase")).toHaveTextContent("loading");
    act(() => jest.advanceTimersByTime(15000));
    expect(screen.getByLabelText("read phase")).toHaveTextContent(
      "unconfirmed",
    );
    fireEvent.click(screen.getByRole("button", { name: "Retry read" }));
    expect(screen.getByLabelText("read phase")).toHaveTextContent("loading");
    expect(mockReadChannel.mock.calls.at(-1)?.[1]).toEqual(["values"]);
    expect(mockReadChannel.mock.calls.at(-1)?.[2]).toBe(snapshot);
  } finally {
    jest.useRealTimers();
  }
});

test("completed calls read their exact checkpoint even when stream projections are empty", async () => {
  mockHistory.mockResolvedValueOnce([
    {
      values: {
        messages: [
          { type: "ai", id: "old-final", content: "previous run answer" },
        ],
      },
    },
  ]);
  render(<Scope />);
  await waitFor(() =>
    expect(screen.getByLabelText("read phase")).toHaveTextContent("ready"),
  );
  await waitFor(() =>
    expect(screen.getByLabelText("child transcript")).toHaveTextContent(
      "previous run answer",
    ),
  );
  expect(mockHistory).toHaveBeenLastCalledWith(
    "remote",
    expect.objectContaining({
      limit: 1,
      checkpoint: { checkpoint_ns: "official-execution-scope" },
    }),
  );
});
