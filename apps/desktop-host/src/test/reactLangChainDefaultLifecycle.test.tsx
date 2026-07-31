import {
  AssistantRuntimeProvider,
  useAui,
  type AssistantApi,
} from "@assistant-ui/react";
import {
  useLangChainStream,
  useStreamRuntime,
} from "@assistant-ui/react-langchain";
import type { AgentServerAdapter } from "@langchain/langgraph-sdk";
import { act, render, waitFor } from "@testing-library/react";
import { useEffect, type ReactNode } from "react";
import { describe, expect, it } from "vitest";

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
  stream: NonNullable<ReturnType<typeof useLangChainStream>>;
};

function RuntimeProbe({
  onSnapshot,
}: {
  onSnapshot: (snapshot: RuntimeSnapshot) => void;
}) {
  const aui = useAui();
  const stream = useLangChainStream();

  useEffect(() => {
    if (stream) onSnapshot({ aui, stream });
  }, [aui, onSnapshot, stream]);

  return null;
}

function Harness({
  adapter,
  children,
}: {
  adapter: AgentServerAdapter;
  children: ReactNode;
}) {
  const runtime = useStreamRuntime({
    assistantId: "agent",
    transport: adapter,
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      {children}
    </AssistantRuntimeProvider>
  );
}

describe("react-langchain official first-submit lifecycle", () => {
  it("lets the official stream create one thread, submit on it, and project output", async () => {
    const adapter = new RecordingAgentServerAdapter();
    let snapshot: RuntimeSnapshot | undefined;
    const view = render(
      <Harness adapter={adapter}>
        <RuntimeProbe
          onSnapshot={(next) => {
            snapshot = next;
          }}
        />
      </Harness>,
    );

    await waitFor(() => expect(snapshot).toBeDefined());

    act(() => {
      snapshot?.aui.thread().append({
        content: [{ text: "Find five compliant names", type: "text" }],
        role: "user",
      });
    });

    await waitFor(() => {
      expect(
        adapter.commands.filter((command) => command.method === "run.start"),
      ).toHaveLength(1);
      expect(snapshot?.stream.threadId).toBe(adapter.threadId);
      expect(adapter.threadId).toMatch(
        /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i,
      );
    });

    const runStart = adapter.commands.find(
      (command) => command.method === "run.start",
    );
    expect(adapter.boundThreadIds).toEqual([adapter.threadId]);
    expect(runStart?.params.config).toMatchObject({
      configurable: { thread_id: adapter.threadId },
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
});
