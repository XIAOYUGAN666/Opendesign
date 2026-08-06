import {
  AssistantRuntimeProvider,
  type AssistantRuntime,
  useAui,
  useAssistantRuntime,
  type AssistantApi,
  type RemoteThreadListAdapter,
} from "@assistant-ui/react";
import {
  useLangChainStream,
  useStreamRuntime,
} from "@assistant-ui/react-langchain";
import type { AgentServerAdapter } from "@langchain/langgraph-sdk";
import { createAssistantStream } from "assistant-stream";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useEffect, type ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { Thread } from "@/components/assistant-ui/thread";

type WireEvent = {
  type: "event";
  event_id: string;
  seq: number;
  method: "lifecycle" | "values";
  params: {
    namespace: string[];
    timestamp: number;
    data: unknown;
  };
};

class AsyncQueue<T> implements AsyncIterable<T> {
  private closed = false;
  private readonly queued: T[] = [];
  private readonly waiters: Array<(result: IteratorResult<T>) => void> = [];

  push(value: T) {
    if (this.closed) return;
    const waiter = this.waiters.shift();
    if (waiter) {
      waiter({ done: false, value });
    } else {
      this.queued.push(value);
    }
  }

  close() {
    this.closed = true;
    while (this.waiters.length > 0) {
      this.waiters.shift()?.({ done: true, value: undefined });
    }
  }

  [Symbol.asyncIterator](): AsyncIterator<T> {
    return {
      next: async () => {
        const value = this.queued.shift();
        if (value !== undefined) return { done: false, value };
        if (this.closed) return { done: true, value: undefined };
        return new Promise<IteratorResult<T>>((resolve) => {
          this.waiters.push(resolve);
        });
      },
    };
  }
}

// Replaces network I/O only. Thread creation, run submission, state
// projection, and assistant-ui integration remain the real framework code.
class RecordingAgentServerAdapter implements AgentServerAdapter {
  threadId = "";
  readonly commands: Array<
    Parameters<AgentServerAdapter["send"]>[0]
  > = [];
  readonly boundThreadIds: string[] = [];
  private readonly replay: WireEvent[] = [];
  private readonly streams = new Set<{
    channels: readonly string[];
    queue: AsyncQueue<WireEvent>;
  }>();
  private sequence = 0;

  setThreadId(threadId: string) {
    this.threadId = threadId;
    this.boundThreadIds.push(threadId);
  }

  async open() {}

  async send(command: Parameters<AgentServerAdapter["send"]>[0]) {
    this.commands.push(command);
    if (command.method === "run.start") {
      this.emit("lifecycle", {
        event: "running",
        graph_name: "agent",
      });
      this.emit("values", {
        messages: [
          {
            content: "Find five compliant names",
            id: "server-user-1",
            type: "human",
          },
          {
            content: "Found five compliant names.",
            id: "server-assistant-1",
            type: "ai",
          },
        ],
      });
      this.emit("lifecycle", {
        event: "completed",
        graph_name: "agent",
      });

      return {
        id: command.id,
        result: { run_id: "run-1" },
        type: "success",
      } as never;
    }

    return {
      id: command.id,
      result: {},
      type: "success",
    } as never;
  }

  async *events(): AsyncIterable<never> {}

  openEventStream(
    params: Parameters<
      NonNullable<AgentServerAdapter["openEventStream"]>
    >[0],
  ) {
    const queue = new AsyncQueue<WireEvent>();
    const stream = { channels: params.channels, queue };
    this.streams.add(stream);
    for (const event of this.replay) {
      if (this.matches(event, stream.channels)) queue.push(event);
    }

    return {
      close: () => {
        this.streams.delete(stream);
        queue.close();
      },
      events: queue as never,
      ready: Promise.resolve(),
    };
  }

  async close() {
    for (const stream of this.streams) stream.queue.close();
    this.streams.clear();
  }

  private emit(method: WireEvent["method"], data: unknown) {
    const event: WireEvent = {
      event_id: `event-${++this.sequence}`,
      method,
      params: {
        data,
        namespace: [],
        timestamp: Date.now(),
      },
      seq: this.sequence,
      type: "event",
    };
    this.replay.push(event);
    for (const stream of this.streams) {
      if (this.matches(event, stream.channels)) stream.queue.push(event);
    }
  }

  private matches(event: WireEvent, channels: readonly string[]) {
    return channels.includes(event.method);
  }
}

type RuntimeSnapshot = {
  aui: AssistantApi;
  runtime: AssistantRuntime;
  stream: NonNullable<ReturnType<typeof useLangChainStream>>;
};

function RuntimeProbe({
  onSnapshot,
}: {
  onSnapshot: (snapshot: RuntimeSnapshot) => void;
}) {
  const aui = useAui();
  const runtime = useAssistantRuntime();
  const stream = useLangChainStream();

  useEffect(() => {
    if (stream) onSnapshot({ aui, runtime, stream });
  }, [aui, onSnapshot, runtime, stream]);

  return null;
}

function Harness({
  adapter,
  threadListAdapter,
  children,
}: {
  adapter: AgentServerAdapter;
  threadListAdapter: RemoteThreadListAdapter;
  children: ReactNode;
}) {
  const runtime = useStreamRuntime({
    assistantId: "agent",
    transport: adapter,
    unstable_threadListAdapter: threadListAdapter,
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      {children}
    </AssistantRuntimeProvider>
  );
}

type CatalogThread = Awaited<
  ReturnType<RemoteThreadListAdapter["fetch"]>
>;

function deferred<T>() {
  let reject!: (reason?: unknown) => void;
  let resolve!: (value: T | PromiseLike<T>) => void;
  const promise = new Promise<T>((nextResolve, nextReject) => {
    resolve = nextResolve;
    reject = nextReject;
  });

  return { promise, reject, resolve };
}

function makeThreadListAdapter({
  initialize = async () => ({
    remoteId: "server-thread-1",
    externalId: "server-thread-1",
  }),
  listedThreads = [],
}: {
  initialize?: RemoteThreadListAdapter["initialize"];
  listedThreads?: CatalogThread[];
} = {}) {
  return {
    list: vi.fn(async () => ({ threads: listedThreads })),
    initialize: vi.fn(initialize),
    fetch: vi.fn(async (threadId: string) => {
      return (
        listedThreads.find((thread) => thread.remoteId === threadId) ?? {
          remoteId: threadId,
          externalId: threadId,
          status: "regular" as const,
        }
      );
    }),
    rename: vi.fn(async () => undefined),
    updateCustom: vi.fn(async () => undefined),
    archive: vi.fn(async () => undefined),
    unarchive: vi.fn(async () => undefined),
    delete: vi.fn(async () => undefined),
    generateTitle: vi.fn(async () =>
      createAssistantStream((controller) => {
        controller.appendText("New Chat");
      }),
    ),
  } satisfies RemoteThreadListAdapter;
}

function runStartCommands(transport: RecordingAgentServerAdapter) {
  return transport.commands.filter((command) => command.method === "run.start");
}

describe("react-langchain official first-submit lifecycle", () => {
  it("initializes one Agent Server thread before the first composer click submits", async () => {
    const user = userEvent.setup();
    const transport = new RecordingAgentServerAdapter();
    const initializeDeferred = deferred<{
      remoteId: string;
      externalId: string;
    }>();
    const threadListAdapter = makeThreadListAdapter({
      initialize: () => initializeDeferred.promise,
    });
    let snapshot: RuntimeSnapshot | undefined;
    const view = render(
      <Harness adapter={transport} threadListAdapter={threadListAdapter}>
        <RuntimeProbe
          onSnapshot={(next) => {
            snapshot = next;
          }}
        />
        <Thread />
      </Harness>,
    );

    await waitFor(() => expect(snapshot).toBeDefined());
    expect(threadListAdapter.initialize).not.toHaveBeenCalled();
    expect(runStartCommands(transport)).toHaveLength(0);

    await user.type(screen.getByRole("textbox", { name: "消息输入" }), "查找五个名称");
    await user.click(screen.getByRole("button", { name: "发送" }));

    expect(threadListAdapter.initialize).toHaveBeenCalledTimes(1);
    expect(runStartCommands(transport)).toHaveLength(0);

    act(() => {
      initializeDeferred.resolve({
        remoteId: "server-thread-1",
        externalId: "server-thread-1",
      });
    });

    await waitFor(() => {
      expect(runStartCommands(transport)).toHaveLength(1);
    });

    expect(snapshot?.stream.threadId).toBe("server-thread-1");
    expect(runStartCommands(transport)[0]?.params.config).toMatchObject({
      configurable: { thread_id: "server-thread-1" },
    });

    await waitFor(() => {
      const text = snapshot?.aui
        .thread()
        .getState()
        .messages.flatMap((message) =>
          message.content
            .filter((part) => part.type === "text")
            .map((part) => part.text),
        );
      expect(text).toContain("Found five compliant names.");
    });

    view.unmount();
  });

  it("keeps composer text and permits retry after initialization fails", async () => {
    const user = userEvent.setup();
    const transport = new RecordingAgentServerAdapter();
    const threadListAdapter = makeThreadListAdapter({
      initialize: vi
        .fn()
        .mockRejectedValueOnce(new Error("Agent Server unavailable"))
        .mockResolvedValueOnce({
          remoteId: "server-thread-retry",
          externalId: "server-thread-retry",
        }),
    });
    const view = render(
      <Harness adapter={transport} threadListAdapter={threadListAdapter}>
        <Thread />
      </Harness>,
    );
    const input = screen.getByRole("textbox", { name: "消息输入" });

    await user.type(input, "失败后仍应保留");
    await user.click(screen.getByRole("button", { name: "发送" }));

    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent("Agent Server unavailable"),
    );
    expect(input).toHaveValue("失败后仍应保留");

    await user.click(screen.getByRole("button", { name: "发送" }));
    await waitFor(() => expect(runStartCommands(transport)).toHaveLength(1));
    expect(threadListAdapter.initialize).toHaveBeenCalledTimes(2);

    view.unmount();
  });

  it("uses the same first-send gate for Enter", async () => {
    const user = userEvent.setup();
    const transport = new RecordingAgentServerAdapter();
    const threadListAdapter = makeThreadListAdapter();
    const view = render(
      <Harness adapter={transport} threadListAdapter={threadListAdapter}>
        <Thread />
      </Harness>,
    );

    await user.type(screen.getByRole("textbox", { name: "消息输入" }), "回车发送");
    await user.keyboard("{Enter}");

    await waitFor(() => expect(runStartCommands(transport)).toHaveLength(1));
    expect(threadListAdapter.initialize).toHaveBeenCalledTimes(1);
    view.unmount();
  });

  it("deduplicates rapid first-send clicks while initialization is pending", async () => {
    const user = userEvent.setup();
    const transport = new RecordingAgentServerAdapter();
    const initializeDeferred = deferred<{
      remoteId: string;
      externalId: string;
    }>();
    const threadListAdapter = makeThreadListAdapter({
      initialize: () => initializeDeferred.promise,
    });
    const view = render(
      <Harness adapter={transport} threadListAdapter={threadListAdapter}>
        <Thread />
      </Harness>,
    );

    await user.type(screen.getByRole("textbox", { name: "消息输入" }), "只发送一次");
    const send = screen.getByRole("button", { name: "发送" });
    await user.click(send);
    await user.click(send);

    expect(threadListAdapter.initialize).toHaveBeenCalledTimes(1);
    expect(runStartCommands(transport)).toHaveLength(0);

    act(() => {
      initializeDeferred.resolve({
        remoteId: "server-thread-1",
        externalId: "server-thread-1",
      });
    });
    await waitFor(() => expect(runStartCommands(transport)).toHaveLength(1));
    view.unmount();
  });

  it("does not create a thread on mount or when switching to a new task", async () => {
    const transport = new RecordingAgentServerAdapter();
    const threadListAdapter = makeThreadListAdapter();
    let snapshot: RuntimeSnapshot | undefined;
    const view = render(
      <Harness adapter={transport} threadListAdapter={threadListAdapter}>
        <RuntimeProbe onSnapshot={(next) => { snapshot = next; }} />
        <Thread />
      </Harness>,
    );

    await waitFor(() => expect(snapshot).toBeDefined());
    expect(threadListAdapter.initialize).not.toHaveBeenCalled();

    await act(async () => {
      await snapshot?.runtime.threads.switchToNewThread();
    });

    expect(threadListAdapter.initialize).not.toHaveBeenCalled();
    expect(runStartCommands(transport)).toHaveLength(0);
    view.unmount();
  });

  it("continues a listed historical external ID without creating another thread", async () => {
    const user = userEvent.setup();
    const transport = new RecordingAgentServerAdapter();
    const threadListAdapter = makeThreadListAdapter({
      listedThreads: [
        {
          remoteId: "server-thread-history",
          externalId: "server-thread-history",
          status: "regular",
          title: "历史任务",
        },
      ],
    });
    let snapshot: RuntimeSnapshot | undefined;
    const view = render(
      <Harness adapter={transport} threadListAdapter={threadListAdapter}>
        <RuntimeProbe onSnapshot={(next) => { snapshot = next; }} />
        <Thread />
      </Harness>,
    );

    await waitFor(() => expect(snapshot).toBeDefined());
    await act(async () => {
      await snapshot?.runtime.threads.getLoadThreadsPromise();
      await snapshot?.runtime.threads.switchToThread("server-thread-history");
    });
    await waitFor(() =>
      expect(snapshot?.stream.threadId).toBe("server-thread-history"),
    );

    await user.type(screen.getByRole("textbox", { name: "消息输入" }), "继续历史任务");
    await user.click(screen.getByRole("button", { name: "发送" }));

    await waitFor(() => expect(runStartCommands(transport)).toHaveLength(1));
    expect(threadListAdapter.initialize).not.toHaveBeenCalled();
    expect(runStartCommands(transport)[0]?.params.config).toMatchObject({
      configurable: { thread_id: "server-thread-history" },
    });
    view.unmount();
  });
});
