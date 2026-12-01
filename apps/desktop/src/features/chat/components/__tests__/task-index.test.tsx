import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  TaskPresentationProvider,
  SubagentSelector,
} from "@/features/chat/components/task-presentation";
import {
  SidePanelProvider,
  useSidePanel,
  type PanelOwner,
} from "@/features/chat/components/sidepanel/sidepanel-context";
const mockUi: unknown[] = [];
const mockMessages = jest.fn();
const mockValues = jest.fn();
let mockAgents = new Map();
let mockStream: Record<string, unknown> = {};
jest.mock("@assistant-ui/react", () => ({
  ...jest.requireActual("@assistant-ui/react"),
  useAuiState: (selector: (s: { thread: { isRunning: boolean } }) => unknown) =>
    selector({ thread: { isRunning: !!mockStream.isLoading } }),
}));
jest.mock("@assistant-ui/react-langchain", () => ({
  ...jest.requireActual("@assistant-ui/react-langchain"),
  useLangChainSubagents: () => mockAgents,
  useLangChainStream: () => mockStream,
  useLangChainState: () => mockUi,
}));
jest.mock("@langchain/react", () => ({
  ...jest.requireActual("@langchain/react"),
  useMessages: (...args: unknown[]) => mockMessages(...args),
  useValues: (...args: unknown[]) => mockValues(...args),
}));
const owner: PanelOwner = {
  connectionKey: "server",
  threadId: "local",
  remoteId: "remote",
};
function Probe() {
  const panel = useSidePanel();
  return <output>{panel.open ? panel.selection?.toolCallId : "closed"}</output>;
}
function Scope() {
  return (
    <SidePanelProvider owner={owner}>
      <TaskPresentationProvider>
        <SubagentSelector />
        <Probe />
      </TaskPresentationProvider>
    </SidePanelProvider>
  );
}
const snapshot = (id: string, namespace = ["discovery", id]) => ({
  id,
  name: "same-name",
  namespace,
  parentId: null,
  depth: 0,
  status: "complete",
  taskInput: `description ${id}`,
  startedAt: new Date("2026-10-28T00:00:00Z"),
  completedAt: new Date("2026-10-28T00:00:02Z"),
});
beforeEach(() => {
  window.localStorage.clear();
  mockMessages.mockClear();
  mockValues.mockClear();
  mockAgents = new Map(["a", "b", "c"].map((id) => [id, snapshot(id)]));
  mockStream = {
    threadId: "remote",
    isThreadLoading: false,
    messages: [
      {
        id: "turn1",
        tool_calls: [
          { id: "a", name: "task" },
          { id: "search", name: "search_knowledge" },
        ],
      },
      {
        id: "turn2",
        tool_calls: [
          { id: "b", name: "task" },
          { id: "c", name: "task" },
        ],
      },
    ],
  };
});
test("three calls across turns share a single selector; opening menu starts no scoped readers", async () => {
  render(<Scope />);
  await userEvent
    .setup()
    .click(screen.getByRole("button", { name: "3 个子智能体" }));
  const list = screen.getByRole("list", { name: "子智能体调用" });
  expect(list.querySelectorAll("li")).toHaveLength(3);
  expect(mockMessages).not.toHaveBeenCalled();
  expect(mockValues).not.toHaveBeenCalled();
  await userEvent.setup().click(list.querySelectorAll("button")[1]!);
  expect(screen.getByRole("status")).toHaveTextContent("b");
  await waitFor(() =>
    expect(screen.queryByRole("list")).not.toBeInTheDocument(),
  );
});
test("namespace promotion does not duplicate a task", () => {
  const view = render(<Scope />);
  mockAgents = new Map(
    [...mockAgents].map(([id]) => [id, snapshot(id, ["real", id])]),
  );
  view.rerender(<Scope />);
  expect(screen.getByRole("button", { name: "3 个子智能体" })).toBeVisible();
});
test("thread switch and hydration never flash previous count", () => {
  mockStream = { ...mockStream, threadId: "other" };
  render(<Scope />);
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});
test("ambiguous native ownership is unavailable rather than guessed", () => {
  mockStream = {
    ...mockStream,
    messages: [
      { id: "one", tool_calls: [{ id: "a" }] },
      { id: "two", tool_calls: [{ id: "a" }] },
    ],
  };
  render(<Scope />);
  expect(screen.getByText("子智能体记录暂不可用")).toBeVisible();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});

test("partial discovery is not reported as a complete count", () => {
  mockAgents.delete("c");
  render(<Scope />);
  expect(screen.getByText("子智能体记录暂不可用")).toBeVisible();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});

test("the selector indicates running calls while task rows use the shared role icon", async () => {
  mockStream.isLoading = true;
  mockAgents.set("a", {
    ...snapshot("a"),
    status: "running",
    completedAt: undefined,
  });
  const view = render(<Scope />);
  expect(screen.getAllByLabelText("子智能体运行中")).toHaveLength(1);
  await userEvent
    .setup()
    .click(screen.getByRole("button", { name: /3 个子智能体/ }));
  expect(screen.getAllByLabelText("子智能体运行中")).toHaveLength(1);
  expect(screen.getByRole("list", { name: "子智能体调用" })).toHaveTextContent(
    "运行中",
  );
  mockAgents = new Map(mockAgents).set("a", snapshot("a"));
  view.rerender(<Scope />);
  expect(screen.queryByLabelText("子智能体运行中")).not.toBeInTheDocument();
});

test("rehydrated SDK timestamps never masquerade as original elapsed time", async () => {
  const summary = {
    kind: "summary",
    threadId: "remote",
    logicalRunId: "00000000-0000-0000-0000-000000000001",
    transportRunId: "00000000-0000-0000-0000-000000000001",
    toolCallId: "a",
    ownerMessageId: "turn1",
    startedAt: "2026-10-28T00:00:00Z",
    terminalAt: "2026-10-28T00:00:19Z",
    terminal: "error",
  };
  mockStream.client = {
    store: {
      searchItems: jest.fn().mockResolvedValue({ items: [{ value: summary }] }),
    },
  };
  render(<Scope />);
  await userEvent
    .setup()
    .click(screen.getByRole("button", { name: "3 个子智能体" }));
  await waitFor(() => expect(screen.getByText("用时 19秒")).toBeVisible());
  expect(screen.getByText("运行失败")).toBeVisible();
  expect(screen.queryByText("<1s")).not.toBeInTheDocument();
});
