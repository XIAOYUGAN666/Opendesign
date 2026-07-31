import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ApprovalRuntimeProvider,
  useApprovalRuntime,
} from "@/assistant/approval/ApprovalRuntimeProvider";

const mocks = vi.hoisted(() => ({
  stream: undefined as unknown,
  interrupts: [] as unknown[],
  state: {
    threadListItem: { externalId: "__IGNORED_EXTERNAL_ID__" as string | undefined },
    threads: { mainThreadId: "__LOCALID_IGNORED" as string | undefined },
    thread: { isRunning: false },
  },
}));

vi.mock("@assistant-ui/react", () => ({
  useAuiState: (selector: (state: typeof mocks.state) => unknown) =>
    selector(mocks.state),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useLangChainInterrupts: () => mocks.interrupts,
  useLangChainStream: () => mocks.stream,
}));

function createClient() {
  return {
    store: {
      getItem: vi.fn(),
      putItem: vi.fn(),
      searchItems: vi.fn(),
      deleteItem: vi.fn(),
    },
    threads: {
      getState: vi.fn(),
      updateState: vi.fn(),
    },
  };
}

function ApprovalProbe() {
  const approval = useApprovalRuntime();
  return (
    <>
      <output aria-label="当前审批模式">{approval.mode}</output>
      <output aria-label="自动降级">{String(approval.autoDegraded)}</output>
      <output aria-label="审批草稿">{JSON.stringify(approval.drafts)}</output>
      <button type="button" onClick={() => void approval.setMode("manual")}>
        改为 Manual
      </button>
      <button
        type="button"
        onClick={() =>
          approval.setDraft("checkpoint-1:interrupt-1:0", {
            action: "allow_once",
            decision: { type: "approve" },
            scopeWrite: "none",
          })
        }
      >
        记录草稿
      </button>
    </>
  );
}

describe("ApprovalRuntimeProvider", () => {
  afterEach(() => {
    mocks.stream = undefined;
    mocks.interrupts = [];
    mocks.state.threadListItem.externalId = "__IGNORED_EXTERNAL_ID__";
    mocks.state.threads.mainThreadId = "__LOCALID_IGNORED";
    mocks.state.thread.isRunning = false;
  });

  it("uses Auto immediately and bootstraps a missing default record once", async () => {
    const client = createClient();
    client.store.getItem.mockResolvedValue(null);
    client.threads.getState.mockResolvedValue({ values: {} });
    client.store.putItem.mockResolvedValue(undefined);
    mocks.stream = { client, threadId: "thread-1" };

    render(
      <ApprovalRuntimeProvider>
        <ApprovalProbe />
      </ApprovalRuntimeProvider>,
    );

    expect(screen.getByLabelText("当前审批模式")).toHaveTextContent("auto");
    await waitFor(() => {
      expect(client.store.putItem).toHaveBeenCalledWith(
        ["opendesign", "approval", "settings"],
        "defaults",
        { schema_version: 1, default_mode: "auto" },
        { index: false },
      );
    });
    expect(client.store.putItem).toHaveBeenCalledTimes(1);
  });

  it("restores task mode and reports Auto degradation separately", async () => {
    const client = createClient();
    client.store.getItem.mockResolvedValue({
      value: { schema_version: 1, default_mode: "skip" },
    });
    client.threads.getState.mockResolvedValue({
      values: { task_approval_mode: "manual", auto_degraded: true },
    });
    mocks.stream = { client, threadId: "thread-1" };

    render(
      <ApprovalRuntimeProvider>
        <ApprovalProbe />
      </ApprovalRuntimeProvider>,
    );

    await waitFor(() => {
      expect(screen.getByLabelText("当前审批模式")).toHaveTextContent("manual");
    });
    expect(screen.getByLabelText("自动降级")).toHaveTextContent("true");
  });

  it("uses the react-langchain stream thread id instead of assistant-ui ids", async () => {
    const client = createClient();
    client.store.getItem.mockResolvedValue({
      value: { schema_version: 1, default_mode: "auto" },
    });
    client.threads.getState.mockResolvedValue({ values: {} });
    mocks.state.threads.mainThreadId = "__LOCALID_4HM2MS9";
    mocks.state.threadListItem.externalId = "stale-external-thread";
    mocks.stream = { client, threadId: "server-thread-1" };

    render(
      <ApprovalRuntimeProvider>
        <ApprovalProbe />
      </ApprovalRuntimeProvider>,
    );

    await waitFor(() => {
      expect(client.threads.getState).toHaveBeenCalledWith("server-thread-1");
    });
    expect(client.threads.getState).not.toHaveBeenCalledWith(
      "__LOCALID_4HM2MS9",
    );
    expect(client.threads.getState).not.toHaveBeenCalledWith(
      "stale-external-thread",
    );
  });

  it("does not send an assistant-ui local ID to Agent Server when no stream thread exists", async () => {
    const user = userEvent.setup();
    const client = createClient();
    client.store.getItem.mockResolvedValue({
      value: { schema_version: 1, default_mode: "auto" },
    });
    client.store.putItem.mockResolvedValue(undefined);
    mocks.state.threads.mainThreadId = "__LOCALID_1";
    mocks.stream = { client, threadId: undefined };

    render(
      <ApprovalRuntimeProvider>
        <ApprovalProbe />
      </ApprovalRuntimeProvider>,
    );

    await waitFor(() => expect(client.store.getItem).toHaveBeenCalledOnce());
    await user.click(screen.getByRole("button", { name: "改为 Manual" }));

    expect(client.threads.getState).not.toHaveBeenCalled();
    expect(client.threads.updateState).not.toHaveBeenCalled();
    expect(client.threads.getState).not.toHaveBeenCalledWith("__LOCALID_1");
    expect(client.threads.updateState).not.toHaveBeenCalledWith(
      "__LOCALID_1",
      expect.anything(),
    );
  });

  it("updates the idle task before persisting the new global default", async () => {
    const user = userEvent.setup();
    const order: string[] = [];
    const client = createClient();
    client.store.getItem.mockResolvedValue({
      value: { schema_version: 1, default_mode: "auto" },
    });
    client.threads.getState.mockResolvedValue({ values: {} });
    client.threads.updateState.mockImplementation(async () => {
      order.push("task");
      return {};
    });
    client.store.putItem.mockImplementation(async () => {
      order.push("default");
    });
    mocks.stream = { client, threadId: "thread-1" };

    render(
      <ApprovalRuntimeProvider>
        <ApprovalProbe />
      </ApprovalRuntimeProvider>,
    );

    await user.click(screen.getByRole("button", { name: "改为 Manual" }));

    await waitFor(() => {
      expect(screen.getByLabelText("当前审批模式")).toHaveTextContent("manual");
    });
    expect(client.threads.updateState).toHaveBeenCalledWith("thread-1", {
      values: { task_approval_mode: "manual" },
    });
    expect(order).toEqual(["task", "default"]);
  });

  it("keeps unsent approval drafts scoped to their thread while switching views", async () => {
    const user = userEvent.setup();
    const client = createClient();
    client.store.getItem.mockResolvedValue({
      value: { schema_version: 1, default_mode: "auto" },
    });
    client.threads.getState.mockResolvedValue({ values: {} });
    mocks.stream = { client, threadId: "thread-1" };

    const view = render(
      <ApprovalRuntimeProvider>
        <ApprovalProbe />
      </ApprovalRuntimeProvider>,
    );
    await user.click(screen.getByRole("button", { name: "记录草稿" }));
    expect(screen.getByLabelText("审批草稿")).toHaveTextContent("checkpoint-1");

    mocks.stream = { client, threadId: "thread-2" };
    view.rerender(
      <ApprovalRuntimeProvider>
        <ApprovalProbe />
      </ApprovalRuntimeProvider>,
    );
    expect(screen.getByLabelText("审批草稿")).toHaveTextContent("{}");

    mocks.stream = { client, threadId: "thread-1" };
    view.rerender(
      <ApprovalRuntimeProvider>
        <ApprovalProbe />
      </ApprovalRuntimeProvider>,
    );
    expect(screen.getByLabelText("审批草稿")).toHaveTextContent("checkpoint-1");
  });
});
