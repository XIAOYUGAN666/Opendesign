import { http, HttpResponse } from "msw";

export type FixtureMessage = {
  readonly id: string;
  readonly type: "human" | "ai";
  readonly content: string;
};

export type AgentServerFixture = ReturnType<typeof createAgentServerFixture>;

type FixtureThread = {
  readonly thread_id: string;
  readonly created_at: string;
  updated_at: string;
  state_updated_at: string;
  metadata: Record<string, unknown>;
  status: "idle";
  values: { messages: FixtureMessage[] };
  pendingAssistant?: FixtureMessage;
  interrupts: Record<string, unknown>;
  events: Array<Record<string, unknown>>;
};

const now = () => new Date().toISOString();

function sseResponse(
  events: Array<Record<string, unknown>>,
  delayMs: number,
  failAfter: number | undefined,
  pauseAfter: number | undefined,
  onPause: (release: () => void) => void,
  onFailure: () => void,
  onComplete: () => void,
  keepOpenWhenExhausted: boolean,
) {
  const encoder = new TextEncoder();
  let index = 0;
  let paused = false;
  let streamClosed = false;
  let releaseExhausted: (() => void) | undefined;
  const body = new ReadableStream<Uint8Array>({
    async pull(controller) {
      if (!paused && pauseAfter !== undefined && index >= pauseAfter) {
        paused = true;
        await new Promise<void>((resolve) => onPause(resolve));
      }
      const event = events[index++];
      if (!event) {
        if (keepOpenWhenExhausted) {
          await new Promise<void>((resolve) => {
            releaseExhausted = resolve;
          });
          if (!streamClosed) {
            streamClosed = true;
            controller.close();
          }
          return;
        }
        streamClosed = true;
        controller.close();
        return;
      }
      if (failAfter !== undefined && index > failAfter) {
        onFailure();
        controller.error(new Error("fixture transport lost"));
        return;
      }
      if (delayMs > 0)
        await new Promise((resolve) => setTimeout(resolve, delayMs));
      controller.enqueue(encoder.encode(`data: ${JSON.stringify(event)}\n\n`));
      if (
        event.method === "lifecycle" &&
        (event.params as { data?: { event?: unknown } }).data?.event ===
          "completed"
      ) {
        onComplete();
      }
    },
    cancel() {
      streamClosed = true;
      releaseExhausted?.();
    },
  });
  return new HttpResponse(body, {
    headers: {
      "content-type": "text/event-stream",
      "cache-control": "no-cache",
      connection: "keep-alive",
    },
  });
}

function threadProjection(thread: FixtureThread) {
  return {
    thread_id: thread.thread_id,
    created_at: thread.created_at,
    updated_at: thread.updated_at,
    state_updated_at: thread.state_updated_at,
    metadata: thread.metadata,
    status: thread.status,
    values: thread.values,
    interrupts: thread.interrupts,
  };
}

function stateProjection(thread: FixtureThread) {
  return {
    values: thread.values,
    next: [],
    tasks: [],
    metadata: { step: thread.values.messages.length },
    checkpoint: { checkpoint_id: `checkpoint-${thread.thread_id}` },
  };
}

function eventEnvelope(
  seq: number,
  method: string,
  data: Record<string, unknown>,
) {
  return {
    type: "event",
    seq,
    method,
    params: { namespace: [], data },
  };
}

export function createAgentServerFixture() {
  const threads = new Map<string, FixtureThread>();
  const requests: Array<{ method: string; url: string; body: unknown }> = [];
  let threadNumber = 0;
  let commandNumber = 0;
  let streamDelayMs = 0;
  let streamFailureAfter: number | undefined;
  let streamPauseAfter: number | undefined;
  let releasePausedStream: (() => void) | undefined;
  let streamFailureCount = 0;
  let streamEventsEnabled = true;
  let stateGate: { promise: Promise<void>; release: () => void } | undefined;

  const ensureThread = (threadId: string) => {
    let thread = threads.get(threadId);
    if (!thread) {
      const timestamp = now();
      thread = {
        thread_id: threadId,
        created_at: timestamp,
        updated_at: timestamp,
        state_updated_at: timestamp,
        metadata: { owner: "workbench-test" },
        status: "idle",
        values: { messages: [] },
        interrupts: {},
        events: [],
      };
      threads.set(threadId, thread);
    }
    return thread;
  };

  const appendRun = (thread: FixtureThread, input: unknown) => {
    const inputMessages =
      input && typeof input === "object" && "messages" in input
        ? (input as { messages?: unknown }).messages
        : undefined;
    const human = Array.isArray(inputMessages)
      ? [...inputMessages]
          .reverse()
          .find(
            (message): message is Record<string, unknown> =>
              Boolean(message) &&
              typeof message === "object" &&
              message !== null,
          )
      : undefined;
    const text = typeof human?.content === "string" ? human.content : "";
    const humanId =
      typeof human?.id === "string" ? human.id : `human-${commandNumber}`;
    const assistantId = `assistant-${commandNumber}`;
    const assistantText = `已收到：${text}`;
    const firstChunk = assistantText.slice(0, 2);
    const remainingChunks = assistantText.slice(2);
    thread.values.messages = [
      ...thread.values.messages,
      { id: humanId, type: "human", content: text },
    ];
    thread.pendingAssistant = {
      id: assistantId,
      type: "ai",
      content: assistantText,
    };
    thread.updated_at = now();
    thread.state_updated_at = thread.updated_at;
    const baseSeq = thread.events.length;
    const partialAssistant: FixtureMessage = {
      id: assistantId,
      type: "ai",
      content: firstChunk,
    };
    thread.events.push(
      eventEnvelope(baseSeq + 1, "values", {
        messages: thread.values.messages.filter(
          (message) => message.type === "human",
        ),
      }),
      eventEnvelope(baseSeq + 2, "messages", {
        event: "message-start",
        id: assistantId,
        role: "ai",
      }),
      eventEnvelope(baseSeq + 3, "messages", {
        event: "content-block-start",
        index: 0,
        content: { type: "text", text: "" },
      }),
      eventEnvelope(baseSeq + 4, "messages", {
        event: "content-block-delta",
        index: 0,
        content: { type: "text", text: firstChunk },
      }),
      eventEnvelope(baseSeq + 5, "values", {
        messages: [...thread.values.messages, partialAssistant],
      }),
      eventEnvelope(baseSeq + 6, "messages", {
        event: "content-block-delta",
        index: 0,
        content: { type: "text", text: remainingChunks },
      }),
      eventEnvelope(baseSeq + 7, "messages", {
        event: "content-block-finish",
        index: 0,
        content: { type: "text", text: assistantText },
      }),
      eventEnvelope(baseSeq + 8, "messages", {
        event: "message-finish",
        usage: {},
      }),
      eventEnvelope(baseSeq + 9, "values", {
        messages: [...thread.values.messages, thread.pendingAssistant!],
      }),
      eventEnvelope(baseSeq + 10, "lifecycle", { event: "completed" }),
    );
  };

  const handlers = [
    http.post("http://127.0.0.1:2024/threads/search", async ({ request }) => {
      const body = await request.json().catch(() => undefined);
      requests.push({ method: request.method, url: request.url, body });
      return HttpResponse.json(
        [...threads.values()]
          .sort((a, b) => b.updated_at.localeCompare(a.updated_at))
          .map(threadProjection),
      );
    }),
    http.post("http://127.0.0.1:2024/threads", async ({ request }) => {
      const body = (await request.json().catch(() => undefined)) as
        { thread_id?: unknown; metadata?: Record<string, unknown> } | undefined;
      requests.push({ method: request.method, url: request.url, body });
      const threadId =
        typeof body?.thread_id === "string"
          ? body.thread_id
          : `fixture-thread-${++threadNumber}`;
      const thread = ensureThread(threadId);
      thread.metadata = { ...thread.metadata, ...(body?.metadata ?? {}) };
      return HttpResponse.json(threadProjection(thread));
    }),
    http.get(
      "http://127.0.0.1:2024/threads/:threadId/state",
      async ({ request, params }) => {
        requests.push({
          method: request.method,
          url: request.url,
          body: undefined,
        });
        if (stateGate) {
          const gate = stateGate;
          stateGate = undefined;
          await gate.promise;
        }
        const thread = ensureThread(String(params.threadId));
        return HttpResponse.json(stateProjection(thread));
      },
    ),
    http.get(
      "http://127.0.0.1:2024/threads/:threadId",
      ({ request, params }) => {
        requests.push({
          method: request.method,
          url: request.url,
          body: undefined,
        });
        const thread = ensureThread(String(params.threadId));
        return HttpResponse.json(threadProjection(thread));
      },
    ),
    http.post(
      "http://127.0.0.1:2024/threads/:threadId/history",
      async ({ request, params }) => {
        const body = await request.json().catch(() => undefined);
        requests.push({ method: request.method, url: request.url, body });
        ensureThread(String(params.threadId));
        return HttpResponse.json([]);
      },
    ),
    http.patch(
      "http://127.0.0.1:2024/threads/:threadId",
      async ({ request, params }) => {
        const body = (await request.json().catch(() => undefined)) as
          { metadata?: Record<string, unknown> } | undefined;
        requests.push({ method: request.method, url: request.url, body });
        const thread = ensureThread(String(params.threadId));
        thread.metadata = { ...thread.metadata, ...(body?.metadata ?? {}) };
        return HttpResponse.json(threadProjection(thread));
      },
    ),
    http.post(
      "http://127.0.0.1:2024/threads/:threadId/commands",
      async ({ request, params }) => {
        const body = (await request.json().catch(() => undefined)) as
          { method?: string; params?: { input?: unknown } } | undefined;
        requests.push({ method: request.method, url: request.url, body });
        const thread = ensureThread(String(params.threadId));
        if (body?.method === "run.start") {
          commandNumber += 1;
          appendRun(thread, body.params?.input);
        }
        const result =
          body?.method === "subscription.subscribe"
            ? { subscription_id: `fixture-subscription-${commandNumber++}` }
            : body?.method === "run.start"
              ? { run_id: `fixture-run-${commandNumber}` }
              : body?.method === "state.get"
                ? stateProjection(thread)
                : undefined;
        return HttpResponse.json({ type: "success", result });
      },
    ),
    http.post(
      "http://127.0.0.1:2024/threads/:threadId/runs/:runId/cancel",
      async ({ request, params }) => {
        const body = await request.json().catch(() => undefined);
        requests.push({ method: request.method, url: request.url, body });
        ensureThread(String(params.threadId));
        return HttpResponse.json({ cancelled: true });
      },
    ),
    http.post(
      "http://127.0.0.1:2024/threads/:threadId/stream/events",
      async ({ request, params }) => {
        const body = await request.json().catch(() => undefined);
        requests.push({ method: request.method, url: request.url, body });
        const thread = ensureThread(String(params.threadId));
        return sseResponse(
          streamEventsEnabled ? thread.events : [],
          streamDelayMs,
          streamFailureAfter,
          streamPauseAfter,
          (release) => {
            releasePausedStream = release;
          },
          () => {
            streamFailureCount += 1;
          },
          () => {
            if (thread.pendingAssistant) {
              thread.values.messages = [
                ...thread.values.messages,
                thread.pendingAssistant,
              ];
              thread.pendingAssistant = undefined;
            }
          },
          true,
        );
      },
    ),
  ];

  return {
    handlers,
    threads,
    requests,
    seedThread(threadId: string, messages: FixtureMessage[], metadata = {}) {
      const thread = ensureThread(threadId);
      thread.values.messages = [...messages];
      thread.metadata = { ...thread.metadata, ...metadata };
      return thread;
    },
    promotePendingAssistant(threadId: string) {
      const thread = ensureThread(threadId);
      if (thread.pendingAssistant) {
        thread.values.messages = [
          ...thread.values.messages,
          thread.pendingAssistant,
        ];
        thread.pendingAssistant = undefined;
      }
      return thread;
    },
    authoritativeMessages(threadId: string) {
      return [...ensureThread(threadId).values.messages];
    },
    getThread(threadId: string) {
      return threads.get(threadId);
    },
    setStreamDelay(delayMs: number) {
      streamDelayMs = delayMs;
    },
    setStreamFailureAfter(eventCount: number | undefined) {
      streamFailureAfter = eventCount;
    },
    setStreamPauseAfter(eventCount: number | undefined) {
      streamPauseAfter = eventCount;
    },
    setStreamEventsEnabled(enabled: boolean) {
      streamEventsEnabled = enabled;
    },
    holdNextStateResponse() {
      let release!: () => void;
      const promise = new Promise<void>((resolve) => {
        release = resolve;
      });
      stateGate = { promise, release };
      return release;
    },
    resumeStream() {
      streamPauseAfter = undefined;
      releasePausedStream?.();
      releasePausedStream = undefined;
    },
    get streamFailureCount() {
      return streamFailureCount;
    },
    countRequests(method: string, path: string) {
      return requests.filter(
        (request) =>
          request.method === method && new URL(request.url).pathname === path,
      ).length;
    },
  };
}
