import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { useMemo } from "react";
import type { AssistantRuntime } from "@assistant-ui/react";
import type { useLangChainStream } from "@assistant-ui/react-langchain";
import { STREAM_CONTROLLER } from "@langchain/react";
import { useThreadRefetch } from "@/hooks/use-thread-refetch";
import { getAgentServerFetch } from "@/lib/agent-server/http-transport";

import {
  ApprovalPresentation,
  getOwnedApprovalToolCallIds,
} from "@/components/chat/approval-presentation";
import {
  ThreadLoadingContext,
  type ThreadLoadingContextValue,
} from "@/components/chat/thread-loading-context";

const refetchConnection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent" as const,
  uiAccessToken: "approval-refetch-fixture",
};
async function readHydrationState() {
  const browser = jest
    .spyOn(globalThis, "fetch")
    .mockResolvedValue(new Response("{}", { status: 200 }));
  try {
    const response = await getAgentServerFetch(refetchConnection)(
      `${refetchConnection.agentServerUrl}/threads/thread-a/state`,
    );
    await response.json();
  } finally {
    browser.mockRestore();
  }
}

let mockInterrupts: { id: string; value: unknown }[] = [];
let mockThreadId = "thread-a";
let mockLoading = false;
let mockRunning = false;
let mockStreamLoading = false;
let mockComposerEmpty = true;
let mockRunError: Error | undefined;
let mockMessages = [{ id: "user-a", role: "user" }];
let mockRemoteId: string | undefined;
const mockGetState = jest.fn();
const mockStreamClient = { threads: { getState: mockGetState } };
const mockEndTask = jest.fn();
const mockRefresh = jest.fn();
const taskRuntime = { endTask: mockEndTask, refresh: mockRefresh };
const mockRespond = jest.fn();
const mockRespondAll = jest.fn();
jest.mock("@assistant-ui/react-langchain", () => ({
  useLangChainStream: () => ({
    threadId: mockThreadId,
    client: mockStreamClient,
    isLoading: mockStreamLoading,
  }),
  useLangChainInterrupts: () => mockInterrupts,
  useLangChainError: () => mockRunError,
  useLangChainRespond: () => mockRespond,
  useLangChainRespondAll: () => mockRespondAll,
}));
jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({
      thread: {
        isLoading: mockLoading,
        isRunning: mockRunning,
        messages: mockMessages,
      },
      composer: { isEmpty: mockComposerEmpty },
      threadListItem: {
        id: mockThreadId,
        remoteId: mockRemoteId ?? mockThreadId,
      },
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
  <ApprovalPresentation taskRuntime={taskRuntime}>
    <textarea aria-label="Composer" />
  </ApprovalPresentation>
);
it("opens a human approval dialog without making a decision when dismissed and can reopen it", () => {
  mockInterrupts = [pending("human-approval")];
  render(view());
  expect(screen.getByRole("dialog", { name: "审批工具操作" })).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "稍后处理" }));
  expect(mockRespond).not.toHaveBeenCalled();
  expect(mockRespondAll).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "查看待审批操作" }));
  expect(screen.getByRole("dialog", { name: "审批工具操作" })).toBeVisible();
});
beforeEach(() => {
  mockThreadId = "thread-a";
  mockLoading = false;
  mockRunning = false;
  mockStreamLoading = false;
  mockComposerEmpty = true;
  mockRunError = undefined;
  mockMessages = [{ id: "user-a", role: "user" }];
  mockRemoteId = undefined;
  mockInterrupts = [];
  jest.clearAllMocks();
  mockGetState.mockImplementation(async () => ({
    checkpoint: { checkpoint_id: "cp-1" },
    tasks: mockInterrupts.map((item) => ({ interrupts: [item] })),
  }));
  mockEndTask.mockImplementation(async (request) => ({
    ...request,
    status: "ended",
  }));
  mockRefresh.mockResolvedValue(undefined);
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

it("shows a failed ordinary request without exposing its raw error or retrying", () => {
  mockRunError = new Error("private credential and server path");
  render(view());
  expect(screen.getByRole("alert")).toHaveTextContent("运行请求失败");
  expect(screen.getByRole("textbox")).toBeEnabled();
  expect(screen.queryByText(/private credential/)).not.toBeInTheDocument();
  expect(mockRefresh).not.toHaveBeenCalled();
  expect(mockRespond).not.toHaveBeenCalled();
  expect(mockEndTask).not.toHaveBeenCalled();
});

it("explains an expired plugin lease without claiming an engineering outcome", () => {
  mockRunError = new Error("409: leaseExpired");
  render(view());
  expect(screen.getByRole("alert")).toHaveTextContent("插件连接状态已过期");
  expect(screen.getByRole("alert")).toHaveTextContent("不要重复提交工程操作");
  expect(screen.queryByText(/未执行|leaseExpired/)).not.toBeInTheDocument();
  expect(mockRefresh).not.toHaveBeenCalled();
});

it("hides an earlier request error while the official stream is loading", () => {
  mockRunError = new Error("409: leaseExpired");
  mockStreamLoading = true;
  render(view());
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(mockRefresh).not.toHaveBeenCalled();
});

it("rehydrates a stale replayed approval set from the official checkpoint without responding", async () => {
  mockInterrupts = [
    pending("ended-health"),
    pending("current-point", ["point"]),
  ];
  mockGetState.mockResolvedValue({
    tasks: [{ interrupts: [{ id: "current-point" }] }],
  });
  const result = render(view());
  await waitFor(() => expect(mockRefresh).toHaveBeenCalledTimes(1));
  result.rerender(view());
  expect(mockGetState).toHaveBeenCalledTimes(1);
  expect(mockRespond).not.toHaveBeenCalled();
  expect(mockRespondAll).not.toHaveBeenCalled();
  expect(mockEndTask).not.toHaveBeenCalled();
});

it("does not reload a checkpoint whose approval ID set matches in another order", async () => {
  mockInterrupts = [pending("i2"), pending("i1", ["call-2"])];
  mockGetState.mockResolvedValue({
    tasks: [{ interrupts: [{ id: "i1" }, { id: "i2" }] }],
  });
  render(view());
  await waitFor(() => expect(mockGetState).toHaveBeenCalledTimes(1));
  expect(mockRefresh).not.toHaveBeenCalled();
});

it("does not remount the new Run stream using a checkpoint from the previous user turn", async () => {
  mockMessages = [{ id: "next-user-message", role: "user" }];
  mockInterrupts = [pending("previous-run")];
  mockGetState.mockResolvedValue({
    values: { messages: [{ id: "previous-user-message", type: "human" }] },
    tasks: [],
  });
  const result = render(view());
  await waitFor(() => expect(mockGetState).toHaveBeenCalledTimes(1));
  expect(
    await screen.findByText("正在同步当前任务的审批…"),
  ).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "允许一次" }),
  ).not.toBeInTheDocument();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(mockRefresh).not.toHaveBeenCalled();

  mockInterrupts = [pending("next-run")];
  mockGetState.mockResolvedValue({
    values: { messages: [{ id: "next-user-message", type: "human" }] },
    tasks: [{ interrupts: [{ id: "next-run" }] }],
  });
  result.rerender(view());
  expect(await screen.findByRole("button", { name: "允许一次" })).toBeEnabled();
  expect(mockRefresh).not.toHaveBeenCalled();
  expect(mockRespond).not.toHaveBeenCalled();
  expect(mockEndTask).not.toHaveBeenCalled();
});

it("discards an earlier checkpoint read when a new user turn starts in the same Thread", async () => {
  let resolve!: (state: unknown) => void;
  mockInterrupts = [pending("previous-run")];
  mockGetState.mockImplementationOnce(
    () =>
      new Promise((done) => {
        resolve = done;
      }),
  );
  const result = render(view());
  await waitFor(() => expect(mockGetState).toHaveBeenCalledTimes(1));
  mockMessages = [{ id: "next-user-message", role: "user" }];
  result.rerender(view());
  await waitFor(() => expect(mockGetState).toHaveBeenCalledTimes(2));
  await act(async () =>
    resolve({
      values: { messages: [{ id: "user-a", type: "human" }] },
      tasks: [],
    }),
  );
  expect(mockRefresh).not.toHaveBeenCalled();
  expect(mockRespond).not.toHaveBeenCalled();
  expect(mockEndTask).not.toHaveBeenCalled();
});

it("retains visible approval when its authoritative read fails without polling", async () => {
  mockInterrupts = [pending("i1")];
  mockGetState.mockRejectedValue(new Error("private response unavailable"));
  const result = render(view());
  await act(async () => {});
  result.rerender(view());
  expect(mockGetState).toHaveBeenCalledTimes(1);
  expect(mockRefresh).not.toHaveBeenCalled();
  expect(screen.getByRole("button", { name: "允许一次" })).toBeEnabled();
  expect(screen.queryByText(/private response/)).not.toBeInTheDocument();
});

it("checks the same interrupt identity again after the official projection was cleared", async () => {
  mockInterrupts = [pending("i1")];
  const result = render(view());
  await act(async () => {});
  mockInterrupts = [];
  result.rerender(view());
  mockGetState.mockResolvedValue({ tasks: [] });
  mockInterrupts = [pending("i1")];
  result.rerender(view());
  await waitFor(() => expect(mockRefresh).toHaveBeenCalledTimes(1));
  expect(mockGetState).toHaveBeenCalledTimes(2);
});

it.each(["running", "stream", "draft", "loading", "unbound"])(
  "defers checkpoint reconciliation while %s",
  async (guard) => {
    mockInterrupts = [pending("old")];
    mockGetState.mockResolvedValue({ tasks: [] });
    if (guard === "running") mockRunning = true;
    if (guard === "stream") mockStreamLoading = true;
    if (guard === "draft") mockComposerEmpty = false;
    if (guard === "loading") mockLoading = true;
    if (guard === "unbound") mockRemoteId = "another-thread";
    const result = render(view());
    expect(mockGetState).not.toHaveBeenCalled();
    mockRunning = false;
    mockStreamLoading = false;
    mockComposerEmpty = true;
    mockLoading = false;
    mockRemoteId = undefined;
    result.rerender(view());
    await waitFor(() => expect(mockRefresh).toHaveBeenCalledTimes(1));
  },
);

it.each(["thread", "interrupts", "running", "stream", "draft", "unmount"])(
  "discards a delayed checkpoint response after %s changes",
  async (change) => {
    let finish!: (state: unknown) => void;
    mockInterrupts = [pending("old")];
    mockGetState.mockImplementation(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    );
    const result = render(view());
    await waitFor(() => expect(mockGetState).toHaveBeenCalledTimes(1));
    const finishOriginal = finish;
    if (change === "thread") mockThreadId = "thread-b";
    if (change === "interrupts") mockInterrupts = [pending("new")];
    if (change === "running") mockRunning = true;
    if (change === "stream") mockStreamLoading = true;
    if (change === "draft") mockComposerEmpty = false;
    if (change === "unmount") result.unmount();
    else result.rerender(view());
    await act(async () => finishOriginal({ tasks: [] }));
    expect(mockRefresh).not.toHaveBeenCalled();
  },
);

it("rehydrates the authoritative pending checkpoint once after a resume run error", async () => {
  mockInterrupts = [pending("i1")];
  const result = render(view());
  fireEvent.click(screen.getByRole("button", { name: "允许一次" }));
  await waitFor(() => expect(mockRespond).toHaveBeenCalledTimes(1));
  mockInterrupts = []; // Official respond optimistically clears interrupts.
  mockRunError = new Error("factory failed before dispatch");
  result.rerender(view());
  await waitFor(() => expect(mockRefresh).toHaveBeenCalledTimes(1));
  result.rerender(view());
  expect(mockRefresh).toHaveBeenCalledTimes(1);
  expect(mockRespond).toHaveBeenCalledTimes(1);
  expect(mockEndTask).not.toHaveBeenCalled();
  mockInterrupts = [pending("i1")]; // Only authoritative reload restores choices.
  result.rerender(view());
  expect(screen.getByRole("button", { name: "结束任务" })).toBeInTheDocument();
});

it("does not refresh an unbound or still-loading thread error", () => {
  mockRunError = new Error("run error");
  mockLoading = true;
  const result = render(view());
  expect(mockRefresh).not.toHaveBeenCalled();
  mockLoading = false;
  mockRemoteId = "different-thread";
  result.rerender(view());
  expect(mockRefresh).not.toHaveBeenCalled();
});

it.each([false, true])(
  "does not treat a later user message error as an old approval resume (rollback=%s)",
  async (rollback) => {
    mockInterrupts = [pending("approval-from-task-a")];
    const result = render(view());
    mockInterrupts = [];
    mockRunning = true;
    result.rerender(view());
    mockRunning = false;
    result.rerender(view());

    // Official optimistic messages establish a new user turn before a failed
    // command can roll them back. The earlier approval must stay retired.
    mockMessages = [
      { id: "user-a", role: "user" },
      { id: "user-b", role: "user" },
    ];
    mockRunning = true;
    result.rerender(view());
    if (rollback) mockMessages = [{ id: "user-a", role: "user" }];
    mockRunning = false;
    mockRunError = new Error("new message request rejected");
    result.rerender(view());
    await act(async () => {});

    expect(mockRefresh).not.toHaveBeenCalled();
    expect(mockRespond).not.toHaveBeenCalled();
    expect(screen.getByRole("textbox")).toBeInTheDocument();
  },
);

it("refreshes stale visible approval after a terminal run error without replaying it", async () => {
  mockInterrupts = [pending("old-ended-interrupt")];
  mockGetState.mockResolvedValue({ tasks: [] });
  mockRunError = new Error("model transport failed before any new tool call");
  const result = render(view());
  await waitFor(() => expect(mockRefresh).toHaveBeenCalledTimes(1));
  expect(mockRespond).not.toHaveBeenCalled();
  expect(mockEndTask).not.toHaveBeenCalled();
  mockInterrupts = [];
  result.rerender(view());
  expect(screen.getByRole("textbox")).toBeInTheDocument();
  expect(mockRefresh).toHaveBeenCalledTimes(1);
});

it("preserves a failed submission when the official checkpoint still owns the same approval", async () => {
  mockInterrupts = [pending("i1")];
  mockRespond.mockRejectedValueOnce(new Error("transport unavailable"));
  const result = render(view());
  fireEvent.click(screen.getByRole("button", { name: "拒绝" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("审批提交失败");
  mockRunError = new Error("transport unavailable");
  result.rerender(view());
  await waitFor(() => expect(mockGetState).toHaveBeenCalledTimes(2));
  expect(mockRefresh).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toHaveTextContent("审批提交失败");
  expect(screen.getByRole("button", { name: "拒绝" })).toBeEnabled();
  expect(mockRespond).toHaveBeenCalledTimes(1);
});

it("does not replace a failed approval when authoritative checkpoint reading fails", async () => {
  mockInterrupts = [pending("i1")];
  const result = render(view());
  await waitFor(() => expect(mockGetState).toHaveBeenCalledTimes(1));
  mockGetState.mockRejectedValueOnce(new Error("read unavailable"));
  mockRunError = new Error("transport unavailable");
  result.rerender(view());
  await waitFor(() => expect(mockGetState).toHaveBeenCalledTimes(2));
  expect(mockRefresh).not.toHaveBeenCalled();
  expect(mockRespond).not.toHaveBeenCalled();
  expect(screen.getByRole("button", { name: "拒绝" })).toBeEnabled();
});

it("does not retire an active official runtime when an earlier error is still visible", async () => {
  mockInterrupts = [pending("i1")];
  const result = render(view());
  mockInterrupts = [];
  mockRunning = true;
  mockRunError = new Error("earlier physical run error");
  result.rerender(view());
  expect(mockRefresh).not.toHaveBeenCalled();
  mockRunning = false;
  result.rerender(view());
  await waitFor(() => expect(mockRefresh).toHaveBeenCalledTimes(1));
});

it("defers automatic runtime replacement while an unsent draft exists", async () => {
  mockInterrupts = [pending("stale-interrupt")];
  mockGetState.mockResolvedValue({ tasks: [] });
  mockRunError = new Error("terminal model error");
  mockComposerEmpty = false;
  const result = render(view());
  expect(mockRefresh).not.toHaveBeenCalled();
  mockComposerEmpty = true;
  result.rerender(view());
  await waitFor(() => expect(mockRefresh).toHaveBeenCalledTimes(1));
  expect(mockRespond).not.toHaveBeenCalled();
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
  mockRemoteId = undefined;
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

it("ends the full paused interrupt group at its authoritative checkpoint without rejecting", async () => {
  mockInterrupts = [pending("i2", ["call-2"]), pending("i1")];
  const result = render(view());
  await act(async () =>
    fireEvent.click(screen.getByRole("button", { name: "结束任务" })),
  );
  expect(mockGetState).toHaveBeenCalledWith("thread-a");
  expect(mockEndTask).toHaveBeenCalledWith({
    threadId: "thread-a",
    checkpointId: "cp-1",
    interruptIds: ["i1", "i2"],
    requestId: expect.any(String),
  });
  expect(mockRespond).not.toHaveBeenCalled();
  expect(mockRespondAll).not.toHaveBeenCalled();
  expect(mockRefresh).toHaveBeenCalledTimes(1);
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(screen.getAllByRole("button", { name: "拒绝" })[0]).toBeDisabled();
  mockInterrupts = [];
  result.rerender(view());
  expect(screen.getByRole("textbox")).toBeInTheDocument();
});

it("locks Respond and new messages during ending and does not replay an unknown end", async () => {
  mockInterrupts = [pending("i1")];
  mockEndTask.mockImplementation(async (request) => ({
    ...request,
    status: "externalResultUnknown",
  }));
  render(view());
  await act(async () =>
    fireEvent.click(screen.getByRole("button", { name: "结束任务" })),
  );
  expect(screen.getByRole("status")).toHaveTextContent("核实");
  expect(screen.getByRole("button", { name: "拒绝" })).toBeDisabled();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "结束任务" }));
  expect(mockEndTask).toHaveBeenCalledTimes(1);
  expect(mockRefresh).not.toHaveBeenCalled();
});

it.each(["missing checkpoint", "changed group"])(
  "rejects an end intent with %s",
  async (reason) => {
    mockInterrupts = [pending("i1")];
    mockGetState.mockResolvedValue(
      reason === "missing checkpoint"
        ? { tasks: [{ interrupts: mockInterrupts }] }
        : {
            checkpoint: { checkpoint_id: "cp-new" },
            tasks: [{ interrupts: [pending("i2")] }],
          },
    );
    render(view());
    await act(async () =>
      fireEvent.click(screen.getByRole("button", { name: "结束任务" })),
    );
    expect(mockEndTask).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "拒绝" })).toBeEnabled();
  },
);

it.each(["read", "end"])(
  "discards late %s results after switching Thread",
  async (stage) => {
    let resolve!: (value: unknown) => void;
    const delayed = new Promise((done) => {
      resolve = done;
    });
    mockInterrupts = [pending("i1")];
    const result = render(view());
    // Complete the read-only SDK-projection check before delaying EndTask's own read.
    await act(async () => {});
    if (stage === "read") mockGetState.mockReturnValueOnce(delayed);
    else mockEndTask.mockReturnValueOnce(delayed);
    await act(async () =>
      fireEvent.click(screen.getByRole("button", { name: "结束任务" })),
    );
    mockThreadId = "thread-b";
    mockInterrupts = [pending("i2")];
    result.rerender(view());
    await act(async () =>
      resolve(
        stage === "read"
          ? {
              checkpoint: { checkpoint_id: "cp-1" },
              tasks: [{ interrupts: [pending("i1")] }],
            }
          : { threadId: "thread-a", requestId: "old", status: "ended" },
      ),
    );
    if (stage === "read") expect(mockEndTask).not.toHaveBeenCalled();
    expect(mockRefresh).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "拒绝" })).toBeEnabled();
  },
);

it("discards a late end after the connection runtime changes", async () => {
  let resolve!: (value: unknown) => void;
  mockInterrupts = [pending("i1")];
  mockEndTask.mockReturnValueOnce(
    new Promise((done) => {
      resolve = done;
    }),
  );
  const result = render(view());
  await act(async () =>
    fireEvent.click(screen.getByRole("button", { name: "结束任务" })),
  );
  const replacement = { endTask: jest.fn(), refresh: jest.fn() };
  result.rerender(
    <ApprovalPresentation taskRuntime={replacement}>
      <textarea aria-label="Composer" />
    </ApprovalPresentation>,
  );
  await act(async () =>
    resolve({ status: "ended", threadId: "thread-a", requestId: "old" }),
  );
  expect(mockRefresh).not.toHaveBeenCalled();
  expect(replacement.refresh).not.toHaveBeenCalled();
});

it("keeps transport-unknown and server-ending tasks locked without replay", async () => {
  mockInterrupts = [pending("i1")];
  mockEndTask.mockRejectedValueOnce(new Error("private-token"));
  render(view());
  await act(async () =>
    fireEvent.click(screen.getByRole("button", { name: "结束任务" })),
  );
  expect(screen.getByRole("status")).toHaveTextContent("核实");
  expect(screen.queryByText(/private-token/)).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "允许一次" })).toBeDisabled();
  expect(mockRefresh).not.toHaveBeenCalled();
});

it.each([false, true])(
  "continues only the exact accepted ending request when interrupts disappear=%s",
  async (interruptsDisappear) => {
    mockInterrupts = [pending("i1")];
    mockEndTask.mockImplementationOnce(async (request) => ({
      ...request,
      status: "ending",
    }));
    const result = render(view());
    await act(async () =>
      fireEvent.click(screen.getByRole("button", { name: "结束任务" })),
    );
    const request = mockEndTask.mock.calls[0]![0];
    expect(mockEndTask).toHaveBeenCalledTimes(1);
    expect(mockRefresh).not.toHaveBeenCalled();
    if (interruptsDisappear) {
      mockInterrupts = [];
      result.rerender(view());
    }
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "拒绝" })).toBeDisabled();
    const resume = screen.getByRole("button", { name: "继续结束任务" });
    await act(async () => {
      fireEvent.click(resume);
      fireEvent.click(resume);
    });
    expect(mockEndTask).toHaveBeenCalledTimes(2);
    expect(mockEndTask.mock.calls[1]![0]).toBe(request);
    // One projection check and one exact EndTask admission read; Continue adds none.
    expect(mockGetState).toHaveBeenCalledTimes(2);
    expect(mockRefresh).toHaveBeenCalledTimes(1);
    mockInterrupts = [];
    result.rerender(view());
    expect(screen.getByRole("textbox")).toBeInTheDocument();
  },
);

it("never offers continuation after an accepted end becomes unknown", async () => {
  mockInterrupts = [pending("i1")];
  mockEndTask
    .mockImplementationOnce(async (request) => ({
      ...request,
      status: "ending",
    }))
    .mockImplementationOnce(async (request) => ({
      ...request,
      status: "externalResultUnknown",
    }));
  render(view());
  await act(async () =>
    fireEvent.click(screen.getByRole("button", { name: "结束任务" })),
  );
  await act(async () =>
    fireEvent.click(screen.getByRole("button", { name: "继续结束任务" })),
  );
  expect(
    screen.queryByRole("button", { name: "继续结束任务" }),
  ).not.toBeInTheDocument();
  expect(screen.getByRole("status")).toHaveTextContent("核实");
  expect(mockEndTask).toHaveBeenCalledTimes(2);
  expect(mockRefresh).not.toHaveBeenCalled();
});

it("retries only authoritative reload after ended hydration fails", async () => {
  mockInterrupts = [pending("i1")];
  mockRefresh.mockImplementationOnce(async () => {
    mockInterrupts = [];
    throw new Error("load failed");
  });
  const result = render(view());
  await act(async () =>
    fireEvent.click(screen.getByRole("button", { name: "结束任务" })),
  );
  result.rerender(view());
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "继续结束任务" }),
  ).not.toBeInTheDocument();
  await act(async () =>
    fireEvent.click(screen.getByRole("button", { name: "重新加载任务状态" })),
  );
  expect(mockEndTask).toHaveBeenCalledTimes(1);
  expect(mockRefresh).toHaveBeenCalledTimes(2);
  expect(screen.getByRole("textbox")).toBeInTheDocument();
});

it.each(["Thread", "connection"])(
  "discards a retained intent after leaving and returning to its %s",
  async (identity) => {
    mockInterrupts = [pending("i1")];
    mockEndTask.mockImplementationOnce(async (request) => ({
      ...request,
      status: "ending",
    }));
    const result = render(view());
    await act(async () =>
      fireEvent.click(screen.getByRole("button", { name: "结束任务" })),
    );
    mockInterrupts = [];
    if (identity === "Thread") mockThreadId = "thread-b";
    result.rerender(
      <ApprovalPresentation
        taskRuntime={
          identity === "connection" ? { ...taskRuntime } : taskRuntime
        }
      >
        <textarea aria-label="Composer" />
      </ApprovalPresentation>,
    );
    mockThreadId = "thread-a";
    result.rerender(view());
    expect(
      screen.queryByRole("button", { name: "继续结束任务" }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("textbox")).toBeInTheDocument();
    expect(mockEndTask).toHaveBeenCalledTimes(1);
  },
);

const recoveredRequest = {
  threadId: "thread-a",
  checkpointId: "original-checkpoint",
  interruptIds: ["original-interrupt"],
  requestId: "original-request",
};
const recoveredResult = (
  status: "ending" | "ended" | "externalResultUnknown",
) => ({
  threadId: "thread-a",
  requestId: recoveredRequest.requestId,
  status,
});
it("recovers an ending owner without interrupts and continues the exact accepted request", async () => {
  const readEndTask = jest.fn().mockResolvedValue({
    threadId: "thread-a",
    result: recoveredResult("ending"),
    continuation: recoveredRequest,
  });
  const runtime = { ...taskRuntime, readEndTask };
  render(
    <ApprovalPresentation taskRuntime={runtime}>
      <textarea aria-label="Composer" />
    </ApprovalPresentation>,
  );
  const continueButton = await screen.findByRole("button", {
    name: "继续结束任务",
  });
  await act(async () => fireEvent.click(continueButton));
  expect(readEndTask).toHaveBeenCalledTimes(1);
  expect(readEndTask).toHaveBeenCalledWith("thread-a", expect.any(AbortSignal));
  expect(mockEndTask).toHaveBeenCalledWith(recoveredRequest);
  expect(mockGetState).not.toHaveBeenCalled();
  expect(mockRefresh).toHaveBeenCalledTimes(1);
});
it("shows recovered unknown state without replay or approval submission", async () => {
  mockInterrupts = [pending("i1")];
  const readEndTask = jest.fn().mockResolvedValue({
    threadId: "thread-a",
    result: recoveredResult("externalResultUnknown"),
    continuation: null,
  });
  render(
    <ApprovalPresentation taskRuntime={{ ...taskRuntime, readEndTask }}>
      <textarea aria-label="Composer" />
    </ApprovalPresentation>,
  );
  expect(await screen.findByText(/任务结束结果待核实/)).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "结束任务" }),
  ).not.toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "允许一次" }),
  ).not.toBeInTheDocument();
  expect(mockEndTask).not.toHaveBeenCalled();
  expect(mockRespond).not.toHaveBeenCalled();
});
it("fails closed on recovery read failure and retries only the read explicitly", async () => {
  mockInterrupts = [pending("i1")];
  const readEndTask = jest
    .fn()
    .mockRejectedValueOnce(new Error("unavailable"))
    .mockResolvedValueOnce({
      threadId: "thread-a",
      result: null,
      continuation: null,
    });
  render(
    <ApprovalPresentation taskRuntime={{ ...taskRuntime, readEndTask }}>
      <textarea aria-label="Composer" />
    </ApprovalPresentation>,
  );
  fireEvent.click(
    await screen.findByRole("button", { name: "重新读取任务状态" }),
  );
  expect(
    await screen.findByRole("button", { name: "允许一次" }),
  ).toBeInTheDocument();
  expect(readEndTask).toHaveBeenCalledTimes(2);
  expect(mockEndTask).not.toHaveBeenCalled();
});
it("does not let an old ended owner conceal a new same-Thread approval or reload it", async () => {
  mockInterrupts = [pending("new-run-interrupt")];
  const readEndTask = jest.fn().mockResolvedValue({
    threadId: "thread-a",
    result: recoveredResult("ended"),
    continuation: null,
  });
  render(
    <ApprovalPresentation taskRuntime={{ ...taskRuntime, readEndTask }}>
      <textarea aria-label="Composer" />
    </ApprovalPresentation>,
  );
  expect(
    await screen.findByRole("button", { name: "允许一次" }),
  ).toBeInTheDocument();
  expect(mockRefresh).not.toHaveBeenCalled();
});
it("discards late recovery after changing Thread", async () => {
  let resolve!: (value: unknown) => void;
  const readEndTask = jest
    .fn()
    .mockImplementationOnce(
      () =>
        new Promise((done) => {
          resolve = done;
        }),
    )
    .mockResolvedValue({
      threadId: "thread-b",
      result: null,
      continuation: null,
    });
  const runtime = { ...taskRuntime, readEndTask };
  const element = () => (
    <ApprovalPresentation taskRuntime={runtime}>
      <textarea aria-label="Composer" />
    </ApprovalPresentation>
  );
  const result = render(element());
  await waitFor(() =>
    expect(readEndTask).toHaveBeenCalledWith(
      "thread-a",
      expect.any(AbortSignal),
    ),
  );
  mockThreadId = "thread-b";
  result.rerender(element());
  await act(async () =>
    resolve({
      threadId: "thread-a",
      result: recoveredResult("ending"),
      continuation: recoveredRequest,
    }),
  );
  expect(
    screen.queryByRole("button", { name: "继续结束任务" }),
  ).not.toBeInTheDocument();
  expect(await screen.findByRole("textbox")).toBeInTheDocument();
  expect(mockEndTask).not.toHaveBeenCalled();
});

it("reads once per hydrated connection/Thread rather than on later Runtime loading cycles", async () => {
  const readEndTask = jest.fn().mockResolvedValue({
    threadId: "thread-a",
    result: null,
    continuation: null,
  });
  const runtime = { ...taskRuntime, readEndTask };
  const element = () => (
    <ApprovalPresentation taskRuntime={runtime}>
      <textarea aria-label="Composer" />
    </ApprovalPresentation>
  );
  const result = render(element());
  await waitFor(() => expect(readEndTask).toHaveBeenCalledTimes(1));
  mockLoading = true;
  result.rerender(element());
  mockLoading = false;
  result.rerender(element());
  await act(async () => {});
  expect(readEndTask).toHaveBeenCalledTimes(1);
});
it("discards late recovery after replacing the Agent connection", async () => {
  let resolve!: (value: unknown) => void;
  const oldRead = jest.fn().mockImplementation(
    () =>
      new Promise((done) => {
        resolve = done;
      }),
  );
  const result = render(
    <ApprovalPresentation
      taskRuntime={{ ...taskRuntime, readEndTask: oldRead }}
    >
      <textarea aria-label="Composer" />
    </ApprovalPresentation>,
  );
  await waitFor(() => expect(oldRead).toHaveBeenCalledTimes(1));
  const newRead = jest.fn().mockResolvedValue({
    threadId: "thread-a",
    result: null,
    continuation: null,
  });
  result.rerender(
    <ApprovalPresentation
      taskRuntime={{ ...taskRuntime, readEndTask: newRead }}
    >
      <textarea aria-label="Composer" />
    </ApprovalPresentation>,
  );
  await act(async () =>
    resolve({
      threadId: "thread-a",
      result: recoveredResult("ending"),
      continuation: recoveredRequest,
    }),
  );
  expect(await screen.findByRole("textbox")).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "继续结束任务" }),
  ).not.toBeInTheDocument();
  expect(mockEndTask).not.toHaveBeenCalled();
});

it("keeps the new unsaved Thread composer available without a remote identity", () => {
  mockRemoteId = "";
  const readEndTask = jest.fn();
  render(
    <ApprovalPresentation taskRuntime={{ ...taskRuntime, readEndTask }}>
      <textarea aria-label="Composer" />
    </ApprovalPresentation>,
  );
  expect(screen.getByRole("textbox")).toBeInTheDocument();
  expect(readEndTask).not.toHaveBeenCalled();
});

it("starts the read-only task recovery in parallel with history hydration", async () => {
  mockLoading = true;
  const readEndTask = jest.fn().mockResolvedValue({
    threadId: "thread-a",
    result: null,
    continuation: null,
  });
  render(
    <ApprovalPresentation taskRuntime={{ ...taskRuntime, readEndTask }}>
      <textarea aria-label="Composer" />
    </ApprovalPresentation>,
  );
  await waitFor(() => expect(readEndTask).toHaveBeenCalledTimes(1));
});
it("reads the owner again after navigating through an unhydrated other Thread", async () => {
  const readEndTask = jest
    .fn()
    .mockResolvedValueOnce({
      threadId: "thread-a",
      result: null,
      continuation: null,
    })
    .mockResolvedValue({
      threadId: "thread-a",
      result: recoveredResult("ending"),
      continuation: recoveredRequest,
    });
  const runtime = { ...taskRuntime, readEndTask };
  const element = () => (
    <ApprovalPresentation taskRuntime={runtime}>
      <textarea aria-label="Composer" />
    </ApprovalPresentation>
  );
  const result = render(element());
  await screen.findByRole("textbox");
  mockThreadId = "thread-b";
  mockLoading = true;
  result.rerender(element());
  mockThreadId = "thread-a";
  mockLoading = false;
  result.rerender(element());
  expect(
    await screen.findByRole("button", { name: "继续结束任务" }),
  ).toBeInTheDocument();
  expect(readEndTask).toHaveBeenCalledTimes(2);
});

function loadingContext(
  overrides: Partial<ThreadLoadingContextValue> = {},
): ThreadLoadingContextValue {
  return {
    state: {
      attempt: 1,
      targetId: "thread-a",
      title: "conversation",
      phase: "loading",
      requiresRecovery: true,
    },
    attempt: 1,
    requiresRecovery: true,
    reportApproval: jest.fn(),
    recovery: {
      state: { threadId: "thread-a", result: null, continuation: null },
      confirmEnded: jest.fn(),
    },
    selectThread: jest.fn(),
    newThread: jest.fn(),
    retry: jest.fn(),
    ...overrides,
  };
}
it("consumes shared recovery without a duplicate footer read or loading message", () => {
  const readEndTask = jest.fn();
  const context = loadingContext({
    recovery: { state: "loading", confirmEnded: jest.fn() },
  });
  render(
    <ThreadLoadingContext.Provider value={context}>
      <ApprovalPresentation taskRuntime={{ ...taskRuntime, readEndTask }}>
        <textarea aria-label="Composer" />
      </ApprovalPresentation>
    </ThreadLoadingContext.Provider>,
  );
  expect(readEndTask).not.toHaveBeenCalled();
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});
it("reports approval readiness only when the authoritative checkpoint check settles", async () => {
  mockInterrupts = [pending("i1")];
  let resolve!: (value: unknown) => void;
  mockGetState.mockReturnValue(
    new Promise((done) => {
      resolve = done;
    }),
  );
  const context = loadingContext();
  render(
    <ThreadLoadingContext.Provider value={context}>
      {view()}
    </ThreadLoadingContext.Provider>,
  );
  expect(context.reportApproval).toHaveBeenLastCalledWith(
    "thread-a",
    "loading",
  );
  expect(context.reportApproval).not.toHaveBeenCalledWith("thread-a", "ready");
  await act(async () => resolve({ tasks: [{ interrupts: [{ id: "i1" }] }] }));
  expect(context.reportApproval).toHaveBeenLastCalledWith("thread-a", "ready");
  expect(mockRefresh).not.toHaveBeenCalled();
});
it("reports a failed checkpoint read to the page and retries with its next attempt", async () => {
  mockInterrupts = [pending("i1")];
  mockGetState.mockRejectedValueOnce(new Error("private native failure"));
  const context = loadingContext();
  const element = (value: ThreadLoadingContextValue) => (
    <ThreadLoadingContext.Provider value={value}>
      {view()}
    </ThreadLoadingContext.Provider>
  );
  const result = render(element(context));
  await waitFor(() =>
    expect(context.reportApproval).toHaveBeenLastCalledWith(
      "thread-a",
      "failed",
    ),
  );
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  result.rerender(element({ ...context, attempt: 2 }));
  await waitFor(() =>
    expect(context.reportApproval).toHaveBeenLastCalledWith(
      "thread-a",
      "ready",
    ),
  );
  expect(mockGetState).toHaveBeenCalledTimes(2);
  expect(mockEndTask).not.toHaveBeenCalled();
});
it.each([null, "loading", "failed"] as const)(
  "preserves a new local Run UI while its shared receipt is %s",
  (state) => {
    const context = loadingContext({
      requiresRecovery: false,
      recovery: { state, confirmEnded: jest.fn() },
    });
    const runtime = { ...taskRuntime, readEndTask: jest.fn() };
    const element = () => (
      <ThreadLoadingContext.Provider value={context}>
        <ApprovalPresentation taskRuntime={runtime}>
          <textarea aria-label="Composer" />
        </ApprovalPresentation>
      </ThreadLoadingContext.Provider>
    );
    const result = render(element());
    expect(screen.getByRole("textbox")).toBeInTheDocument();
    mockInterrupts = [pending("current-run")];
    result.rerender(element());
    expect(screen.getByRole("button", { name: "允许一次" })).toBeEnabled();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(runtime.readEndTask).not.toHaveBeenCalled();
  },
);
it("treats an already running runtime as ready and shows its run UI despite stale interrupts", () => {
  mockRunning = true;
  mockInterrupts = [pending("stale-projection")];
  const context = loadingContext();
  render(
    <ThreadLoadingContext.Provider value={context}>
      {view()}
    </ThreadLoadingContext.Provider>,
  );
  expect(context.reportApproval).toHaveBeenLastCalledWith("thread-a", "ready");
  expect(screen.getByRole("textbox")).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: "允许一次" }),
  ).not.toBeInTheDocument();
  expect(mockGetState).not.toHaveBeenCalled();
  expect(mockRefresh).not.toHaveBeenCalled();
});
it.each([true, false])(
  "checks draft-owned approvals without remounting the draft (matching=%s)",
  async (matching) => {
    mockComposerEmpty = false;
    mockInterrupts = [pending("i1")];
    mockGetState.mockResolvedValue({
      tasks: [{ interrupts: [{ id: matching ? "i1" : "changed-approval" }] }],
    });
    const context = loadingContext();
    render(
      <ThreadLoadingContext.Provider value={context}>
        {view()}
      </ThreadLoadingContext.Provider>,
    );
    await waitFor(() =>
      expect(context.reportApproval).toHaveBeenLastCalledWith(
        "thread-a",
        matching ? "ready" : "loading",
      ),
    );
    expect(mockGetState).toHaveBeenCalledTimes(1);
    expect(mockRefresh).toHaveBeenCalledTimes(matching ? 0 : 1);
    expect(mockEndTask).not.toHaveBeenCalled();
  },
);
it("replaces stale I1 with authoritative I2 through in-place hydration while retaining the draft", async () => {
  mockComposerEmpty = false;
  mockInterrupts = [pending("i1")];
  mockGetState.mockResolvedValueOnce({
    tasks: [{ interrupts: [{ id: "i2" }] }],
  });
  const draft = {
    text: "retained engineering draft",
    attachments: [{ id: "selected-file" }],
  };
  const reloadMainThread = jest.fn();
  const runtime = {
    thread: { composer: { getState: () => draft } },
    threads: { reloadMainThread },
  } as unknown as AssistantRuntime;
  const hydrate = jest.fn(async () => {
    await readHydrationState();
    mockInterrupts = [pending("i2", ["new-call"])];
  });
  const stream = {
    [STREAM_CONTROLLER]: {
      hydrate,
      rootStore: {
        getSnapshot: () => ({ threadId: "thread-a", error: undefined }),
      },
    },
  } as unknown as ReturnType<typeof useLangChainStream>;
  function Harness() {
    const refresh = useThreadRefetch({
      stream,
      remoteId: "thread-a",
      runtime,
      connection: refetchConnection,
    });
    const scoped = useMemo(() => ({ ...taskRuntime, refresh }), [refresh]);
    return (
      <ApprovalPresentation taskRuntime={scoped}>
        <textarea aria-label="Composer" />
      </ApprovalPresentation>
    );
  }
  const context = loadingContext();
  const element = () => (
    <ThreadLoadingContext.Provider value={context}>
      <Harness />
    </ThreadLoadingContext.Provider>
  );
  const result = render(element());
  await waitFor(() => expect(hydrate).toHaveBeenCalledTimes(1));
  result.rerender(element());
  await waitFor(() =>
    expect(context.reportApproval).toHaveBeenLastCalledWith(
      "thread-a",
      "ready",
    ),
  );
  expect(screen.getByText("new-call")).toBeInTheDocument();
  expect(screen.queryByText("call-1")).not.toBeInTheDocument();
  expect(draft).toEqual({
    text: "retained engineering draft",
    attachments: [{ id: "selected-file" }],
  });
  expect(reloadMainThread).not.toHaveBeenCalled();
  expect(mockEndTask).not.toHaveBeenCalled();
});
it("recovers cached U1/I1 to authoritative U2/I2 after a failed open without losing draft or attachments", async () => {
  mockComposerEmpty = false;
  mockMessages = [{ id: "user-u1", role: "user" }];
  mockInterrupts = [pending("i1")];
  const authoritative = {
    values: { messages: [{ id: "user-u2", type: "human" }] },
    tasks: [{ interrupts: [{ id: "i2" }] }],
  };
  mockGetState
    .mockRejectedValueOnce(new Error("read unavailable"))
    .mockImplementation(async () => authoritative);
  const draft = {
    text: "preserved draft",
    attachments: [{ id: "preserved-file" }],
  };
  const reloadMainThread = jest.fn();
  const runtime = {
    thread: { composer: { getState: () => draft } },
    threads: { reloadMainThread },
  } as unknown as AssistantRuntime;
  const hydrate = jest.fn(async () => {
    await readHydrationState();
    mockMessages = [{ id: "user-u2", role: "user" }];
    mockInterrupts = [pending("i2", ["current-u2-call"])];
  });
  const stream = {
    [STREAM_CONTROLLER]: {
      hydrate,
      rootStore: {
        getSnapshot: () => ({ threadId: "thread-a", error: undefined }),
      },
    },
  } as unknown as ReturnType<typeof useLangChainStream>;
  function Harness() {
    const refresh = useThreadRefetch({
      stream,
      remoteId: "thread-a",
      runtime,
      connection: refetchConnection,
    });
    const scoped = useMemo(() => ({ ...taskRuntime, refresh }), [refresh]);
    return (
      <ApprovalPresentation taskRuntime={scoped}>
        <textarea aria-label="Composer" />
      </ApprovalPresentation>
    );
  }
  const context = loadingContext();
  const element = (value: ThreadLoadingContextValue) => (
    <ThreadLoadingContext.Provider value={value}>
      <Harness />
    </ThreadLoadingContext.Provider>
  );
  const result = render(element(context));
  await waitFor(() =>
    expect(context.reportApproval).toHaveBeenLastCalledWith(
      "thread-a",
      "failed",
    ),
  );
  const retry = {
    ...context,
    attempt: 2,
    state: { ...context.state, attempt: 2 },
  };
  result.rerender(element(retry));
  await waitFor(() => expect(hydrate).toHaveBeenCalledTimes(1));
  result.rerender(element(retry));
  await waitFor(() =>
    expect(context.reportApproval).toHaveBeenLastCalledWith(
      "thread-a",
      "ready",
    ),
  );
  expect(screen.getByText("current-u2-call")).toBeInTheDocument();
  expect(screen.queryByText("call-1")).not.toBeInTheDocument();
  expect(draft).toEqual({
    text: "preserved draft",
    attachments: [{ id: "preserved-file" }],
  });
  expect(reloadMainThread).not.toHaveBeenCalled();
  expect(mockEndTask).not.toHaveBeenCalled();
  expect(mockRespond).not.toHaveBeenCalled();
});
