import {
  AssistantRuntimeProvider,
  type RemoteThreadListAdapter,
} from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";
import type { AgentServerAdapter } from "@langchain/langgraph-sdk";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { type ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { ActiveThreadRuntimeLifecycle } from "@/assistant/ActiveThreadRuntimeLifecycle";
import { ThreadList } from "@/components/assistant-ui/thread-list";

class CatalogTestTransport implements AgentServerAdapter {
  readonly threadId = "catalog-test-thread";

  async open() {}

  async send() {
    return { id: "command", result: {}, type: "success" } as never;
  }

  async *events(): AsyncIterable<never> {}

  openEventStream() {
    return {
      close: () => undefined,
      events: (async function* () {})() as never,
      ready: Promise.resolve(),
    };
  }

  async close() {}
}

class TrackingCatalogTransport extends CatalogTestTransport {
  openedHandleCount = 0;
  closedHandleCount = 0;

  get activeHandleCount() {
    return this.openedHandleCount - this.closedHandleCount;
  }

  override async getState() {
    return { values: { messages: [] } };
  }

  override openEventStream() {
    this.openedHandleCount += 1;
    let resolveClosed: (() => void) | undefined;
    const closed = new Promise<void>((resolve) => {
      resolveClosed = resolve;
    });

    return {
      close: () => {
        if (!resolveClosed) return;
        this.closedHandleCount += 1;
        resolveClosed();
        resolveClosed = undefined;
      },
      events: (async function* () {
        await closed;
      })() as AsyncIterable<never>,
      ready: Promise.resolve(),
    };
  }
}

function catalogThread(index: number) {
  return {
    remoteId: `server-thread-${index}`,
    externalId: `server-thread-${index}`,
    status: "regular" as const,
    title: `任务 ${index}`,
  };
}

function makeCatalogAdapter() {
  const list = vi.fn(async ({ after }: { after?: string } = {}) => {
    if (after === "offset:20") {
      return { threads: [catalogThread(21)] };
    }

    return {
      threads: Array.from({ length: 20 }, (_, index) => catalogThread(index + 1)),
      nextCursor: "offset:20",
    };
  });

  return {
    list,
    initialize: vi.fn(async (threadId: string) => ({
      remoteId: threadId,
      externalId: threadId,
    })),
    fetch: vi.fn(async (threadId: string) => ({
      remoteId: threadId,
      externalId: threadId,
      status: "regular" as const,
    })),
    rename: vi.fn(async () => undefined),
    updateCustom: vi.fn(async () => undefined),
    archive: vi.fn(async () => undefined),
    unarchive: vi.fn(async () => undefined),
    delete: vi.fn(async () => undefined),
    generateTitle: vi.fn(async () => new ReadableStream()),
  } satisfies RemoteThreadListAdapter;
}

function Harness({
  adapter,
  transport,
  children,
}: {
  adapter: RemoteThreadListAdapter;
  transport: AgentServerAdapter;
  children: ReactNode;
}) {
  const runtime = useStreamRuntime({
    assistantId: "agent",
    transport,
    unstable_threadListAdapter: adapter,
  });

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <ActiveThreadRuntimeLifecycle />
      {children}
    </AssistantRuntimeProvider>
  );
}

describe("ThreadList", () => {
  it("loads the next Agent Server cursor with the official LoadMore primitive", async () => {
    const user = userEvent.setup();
    const adapter = makeCatalogAdapter();
    render(
      <Harness adapter={adapter} transport={new CatalogTestTransport()}>
        <ThreadList />
      </Harness>,
    );

    await screen.findByText("任务 20");
    expect(screen.getAllByRole("button", { name: "加载更多" })).toHaveLength(1);

    await user.click(screen.getByRole("button", { name: "加载更多" }));

    await waitFor(() =>
      expect(adapter.list).toHaveBeenNthCalledWith(2, { after: "offset:20" }),
    );
    expect(await screen.findByText("任务 21")).toBeInTheDocument();
  });

  it("does not accumulate live Agent Server event streams while selecting history", async () => {
    const user = userEvent.setup();
    const adapter = makeCatalogAdapter();
    const transport = new TrackingCatalogTransport();
    render(
      <Harness adapter={adapter} transport={transport}>
        <ThreadList />
      </Harness>,
    );

    await screen.findByText("任务 7");

    let expectedActiveHandleCount = 0;
    for (const taskNumber of [1, 2, 3, 4, 5, 6, 7]) {
      const openedBeforeSelection = transport.openedHandleCount;
      await user.click(screen.getByRole("button", { name: `任务 ${taskNumber}` }));
      await waitFor(() =>
        expect(transport.openedHandleCount).toBeGreaterThan(openedBeforeSelection),
      );

      if (taskNumber === 1) {
        expectedActiveHandleCount = transport.activeHandleCount;
      }
    }

    await waitFor(() =>
      expect(transport.activeHandleCount).toBe(expectedActiveHandleCount),
    );
    expect(transport.closedHandleCount).toBeGreaterThan(0);
  });
});
