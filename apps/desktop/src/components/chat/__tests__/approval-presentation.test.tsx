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
let mockRemoteId: string | undefined;
const mockGetState = jest.fn();
const mockEndTask = jest.fn();
const mockRefresh = jest.fn();
const taskRuntime = { endTask: mockEndTask, refresh: mockRefresh };
const mockRespond = jest.fn();
const mockRespondAll = jest.fn();
jest.mock("@assistant-ui/react-langchain", () => ({
  useLangChainStream: () => ({
    threadId: mockThreadId,
    client: { threads: { getState: mockGetState } },
  }),
  useLangChainInterrupts: () => mockInterrupts,
  useLangChainRespond: () => mockRespond,
  useLangChainRespondAll: () => mockRespondAll,
}));
jest.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: unknown) => unknown) =>
    selector({
      thread: { isLoading: mockLoading },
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
beforeEach(() => {
  mockThreadId = "thread-a";
  mockLoading = false;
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
    if (stage === "read") mockGetState.mockReturnValueOnce(delayed);
    else mockEndTask.mockReturnValueOnce(delayed);
    const result = render(view());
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
    expect(mockGetState).toHaveBeenCalledTimes(1);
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
  expect(readEndTask).toHaveBeenCalledWith("thread-a");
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
  await waitFor(() => expect(readEndTask).toHaveBeenCalledWith("thread-a"));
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
