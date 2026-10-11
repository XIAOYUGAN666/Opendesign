import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import {
  ApprovalPresentation,
  getOwnedApprovalToolCallIds,
} from "@/components/chat/approval-presentation";

let mockInterrupts: { id: string; value: unknown }[] = [];
let mockThreadId = "thread-a";
let mockLoading = false;
const mockRespond = jest.fn();
const mockRespondAll = jest.fn();
jest.mock("@assistant-ui/react-langchain", () => ({
  useLangChainInterrupts: () => mockInterrupts,
  useLangChainRespond: () => mockRespond,
  useLangChainRespondAll: () => mockRespondAll,
}));
jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({
      thread: { isLoading: mockLoading },
      threadListItem: { id: mockThreadId },
    }),
}));
const action = (id: string) => ({
  tool_call_id: id,
  action_hash: "a".repeat(64),
  display: { title: id, summary: "离线项目" },
  reason: "需要确认",
  allowed_options: ["deny", "once"],
});
const pending = (id: string, calls = ["call-1"]) => ({
  id,
  value: {
    actionRequests: calls.map((id) => ({ name: "execute", args: action(id) })),
    reviewConfigs: calls.map(() => ({
      action_name: "execute",
      allowedDecisions: ["approve", "reject"],
    })),
  },
});
const view = () => (
  <ApprovalPresentation>
    <textarea aria-label="Composer" />
  </ApprovalPresentation>
);
beforeEach(() => {
  mockThreadId = "thread-a";
  mockLoading = false;
  mockInterrupts = [];
  jest.clearAllMocks();
  mockRespond.mockResolvedValue(undefined);
  mockRespondAll.mockResolvedValue(undefined);
});
it("keeps children only without current interrupts", () => {
  const result = render(view());
  expect(screen.getByRole("textbox")).toBeInTheDocument();
  mockInterrupts = [pending("i1")];
  result.rerender(view());
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "允许一次" })).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: /在本对话/ }),
  ).not.toBeInTheDocument();
});
it("renders children without interrupts even when Thread is loading", () => {
  mockInterrupts = [];
  mockLoading = true;
  render(view());
  expect(screen.getByRole("textbox")).toBeInTheDocument();
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
});
it("submits a single action once and keeps its request visible until runtime clears", async () => {
  mockInterrupts = [pending("i1")];
  const result = render(view());
  const button = screen.getByRole("button", { name: "允许一次" });
  await act(async () => {
    fireEvent.click(button);
    fireEvent.click(button);
  });
  expect(mockRespond).toHaveBeenCalledTimes(1);
  expect(mockRespond).toHaveBeenCalledWith(
    {
      decisions: [{ type: "approve" }],
    },
    { interruptId: "i1", namespace: [] },
  );
  expect(button).toBeDisabled();
  expect(screen.getByRole("status")).toHaveTextContent("正在提交");
  mockInterrupts = [];
  result.rerender(view());
  expect(screen.getByRole("textbox")).toBeInTheDocument();
});
it("submits every parallel interrupt in one response after all choices", async () => {
  mockInterrupts = [pending("i1"), pending("i2", ["call-2"])];
  render(view());
  fireEvent.click(screen.getAllByRole("button", { name: "拒绝" })[0]!);
  expect(mockRespond).not.toHaveBeenCalled();
  expect(mockRespondAll).not.toHaveBeenCalled();
  expect(
    screen.queryByRole("button", { name: "提交审批决定" }),
  ).not.toBeInTheDocument();
  fireEvent.click(screen.getAllByRole("button", { name: "允许一次" })[1]!);
  await act(async () =>
    fireEvent.click(screen.getByRole("button", { name: "提交审批决定" })),
  );
  expect(mockRespondAll).toHaveBeenCalledTimes(1);
  expect(mockRespondAll).toHaveBeenCalledWith({
    i1: {
      decisions: [{ type: "reject" }],
    },
    i2: {
      decisions: [{ type: "approve" }],
    },
  });
  expect(mockRespond).not.toHaveBeenCalled();
});
it("keeps failed requests retryable without showing error bodies", async () => {
  mockInterrupts = [pending("i1")];
  mockRespond.mockRejectedValueOnce(new Error("private-token"));
  render(view());
  fireEvent.click(screen.getByRole("button", { name: "拒绝" }));
  await waitFor(() => expect(screen.getByRole("alert")).toBeInTheDocument());
  expect(screen.queryByText(/private-token/)).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "拒绝" })).toBeEnabled();
  await act(async () =>
    fireEvent.click(screen.getByRole("button", { name: "拒绝" })),
  );
  expect(mockRespond).toHaveBeenCalledTimes(2);
  expect(mockRespond.mock.calls[1]?.[1]).toEqual({
    interruptId: "i1",
    namespace: [],
  });
});
it("clears selections when the active Thread or interrupt changes", () => {
  mockInterrupts = [pending("i1", ["call-1", "call-2"])];
  const result = render(view());
  fireEvent.click(screen.getAllByRole("button", { name: "拒绝" })[0]!);
  expect(screen.getAllByRole("button", { name: "拒绝" })[0]).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  mockThreadId = "thread-b";
  result.rerender(view());
  expect(
    screen.getAllByRole("button", { name: "拒绝" })[0],
  ).not.toHaveAttribute("aria-pressed", "true");
});
it("fails closed for mixed unsupported or duplicate interrupts", () => {
  mockInterrupts = [pending("i1"), { id: "unknown", value: { kind: "other" } }];
  const result = render(view());
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
  mockInterrupts = [pending("i1"), pending("i1")];
  result.rerender(view());
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});

it("exposes no stale choice or composer during Thread hydration", () => {
  mockInterrupts = [pending("i1")];
  mockLoading = true;
  const result = render(view());
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  mockLoading = false;
  mockInterrupts = [];
  result.rerender(view());
  expect(screen.getByRole("textbox")).toBeInTheDocument();
});

it("ignores a failed response from a Thread that has been left", async () => {
  let reject!: (error: Error) => void;
  mockRespond.mockImplementationOnce(
    () =>
      new Promise((_, fail) => {
        reject = fail;
      }),
  );
  mockInterrupts = [pending("i1")];
  const result = render(view());
  fireEvent.click(screen.getByRole("button", { name: "拒绝" }));
  mockThreadId = "thread-b";
  mockInterrupts = [pending("i2")];
  result.rerender(view());
  await act(async () => reject(new Error("old Thread failure")));
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "拒绝" })).toBeEnabled();
});

it("never mounts resume submission for a readonly legacy checkpoint", () => {
  mockInterrupts = [pending("legacy")];
  render(
    <ApprovalPresentation historyReadOnly>
      <p>历史消息</p>
    </ApprovalPresentation>,
  );
  expect(screen.queryAllByRole("button")).toHaveLength(0);
  expect(screen.getByRole("status")).toHaveTextContent("仅供查看");
  expect(mockRespond).not.toHaveBeenCalled();
});

it("assigns the action owner to the real ancestor task, not other same-name tasks", () => {
  const child = {
    id: "child",
    role: "assistant",
    content: [
      {
        type: "tool-call",
        toolCallId: "call-1",
        toolName: "execute",
        args: {},
      },
    ],
  };
  const root = {
    id: "root",
    role: "assistant",
    content: [
      {
        type: "tool-call",
        toolCallId: "parent",
        toolName: "task",
        args: {},
        messages: [child],
      },
      {
        type: "tool-call",
        toolCallId: "other",
        toolName: "task",
        args: {},
        messages: [],
      },
    ],
  };
  const owned = getOwnedApprovalToolCallIds([pending("i1")], [
    root,
  ] as unknown as Parameters<typeof getOwnedApprovalToolCallIds>[1]);
  expect([...owned].sort()).toEqual(["call-1", "parent"]);
  expect(
    getOwnedApprovalToolCallIds([{ id: "bad", value: {} }], [
      root,
    ] as unknown as Parameters<typeof getOwnedApprovalToolCallIds>[1]).size,
  ).toBe(0);
});
