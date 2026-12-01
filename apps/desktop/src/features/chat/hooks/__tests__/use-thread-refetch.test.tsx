import { renderHook } from "@testing-library/react";
import type { AssistantRuntime } from "@assistant-ui/react";
import type { useLangChainStream } from "@assistant-ui/react-langchain";
import { STREAM_CONTROLLER } from "@langchain/react";
import {
  hasSuccessfulThreadRefetch,
  useThreadRefetch,
} from "@/features/chat/hooks/use-thread-refetch";

import { getAgentServerFetch } from "@/lib/backend/transport/http-transport";

const connection = {
  agentServerUrl: "http://127.0.0.1:8123",
  assistantId: "agent" as const,
  uiAccessToken: "refetch-test",
};
beforeEach(() => {
  jest
    .spyOn(globalThis, "fetch")
    .mockResolvedValue(new Response("{}", { status: 200 }));
});
afterEach(() => {
  jest.restoreAllMocks();
});

function fixture() {
  const snapshot = { threadId: "thread-a", error: undefined as unknown };
  const composer = {
    text: "kept draft",
    attachments: [{ id: "attachment" }],
    queue: [],
    inTransit: [],
    dictation: undefined,
    quote: undefined,
    submission: undefined,
  };
  const state = {
    isRunning: false,
    messages: [],
    voice: undefined,
    speech: undefined,
  };
  const hydrate = jest.fn().mockImplementation(async () => {
    const response = await getAgentServerFetch(connection)(
      `${connection.agentServerUrl}/threads/thread-a/state`,
    );
    await response.json();
  });
  const reloadMainThread = jest.fn().mockResolvedValue(undefined);
  const runtime = {
    thread: { getState: () => state, composer: { getState: () => composer } },
    threads: { reloadMainThread },
  } as unknown as AssistantRuntime;
  const stream = {
    [STREAM_CONTROLLER]: {
      hydrate,
      hydrationPromise: Promise.resolve(),
      rootStore: { getSnapshot: () => snapshot },
    },
  } as unknown as ReturnType<typeof useLangChainStream>;
  return {
    runtime,
    stream,
    snapshot,
    composer,
    state,
    hydrate,
    reloadMainThread,
  };
}
it("rehydrates the same official controller in place while preserving draft and attachments", async () => {
  const f = fixture();
  const { result } = renderHook(() =>
    useThreadRefetch({
      stream: f.stream,
      remoteId: "thread-a",
      runtime: f.runtime,
      connection,
    }),
  );
  await result.current();
  expect(f.hydrate).toHaveBeenCalledWith("thread-a");
  expect(f.reloadMainThread).not.toHaveBeenCalled();
  expect(f.composer.text).toBe("kept draft");
  expect(f.composer.attachments).toEqual([{ id: "attachment" }]);
});
it("scopes a successful repair to the controller, initial promise and unchanged error, and invalidates before a new failure", async () => {
  const f = fixture();
  const { result } = renderHook(() =>
    useThreadRefetch({
      stream: f.stream,
      remoteId: "thread-a",
      runtime: f.runtime,
      connection,
    }),
  );
  await result.current();
  expect(hasSuccessfulThreadRefetch(f.stream)).toBe(true);
  const controller = f.stream![STREAM_CONTROLLER];
  const replacement = {
    ...f.stream,
    [STREAM_CONTROLLER]: { ...controller },
  } as typeof f.stream;
  expect(hasSuccessfulThreadRefetch(replacement)).toBe(false);
  f.hydrate.mockImplementation(async () => {
    f.snapshot.error = new Error("actual new failure");
  });
  await expect(result.current()).rejects.toThrow(
    "Thread state refresh failed.",
  );
  expect(hasSuccessfulThreadRefetch(f.stream)).toBe(false);
});
it("detects a new controller hydration error even when hydrate resolves", async () => {
  const f = fixture();
  f.hydrate.mockImplementation(async () => {
    f.snapshot.error = new Error("private failure");
  });
  const { result } = renderHook(() =>
    useThreadRefetch({
      stream: f.stream,
      remoteId: "thread-a",
      runtime: f.runtime,
      connection,
    }),
  );
  await expect(result.current()).rejects.toThrow(
    "Thread state refresh failed.",
  );
  expect(f.reloadMainThread).not.toHaveBeenCalled();
});
it("accepts successful in-place hydration retaining an older stream error", async () => {
  const f = fixture();
  f.snapshot.error = new Error("old hydration failure");
  const { result } = renderHook(() =>
    useThreadRefetch({
      stream: f.stream,
      remoteId: "thread-a",
      runtime: f.runtime,
      connection,
    }),
  );
  await expect(result.current()).resolves.toBeUndefined();
});
it("refuses to hydrate a different controller thread instead of switching it", async () => {
  const f = fixture();
  const { result } = renderHook(() =>
    useThreadRefetch({
      stream: f.stream,
      remoteId: "thread-b",
      runtime: f.runtime,
      connection,
    }),
  );
  await expect(result.current()).rejects.toThrow();
  expect(f.hydrate).not.toHaveBeenCalled();
});
it.each(["draft", "attachment", "run"])(
  "rejects a legacy runtime remount owning %s",
  async (work) => {
    const f = fixture();
    f.composer.text = "";
    f.composer.attachments = [];
    if (work === "draft") f.composer.text = "unsent";
    if (work === "attachment") f.composer.attachments = [{ id: "attachment" }];
    if (work === "run") f.state.isRunning = true;
    const { result } = renderHook(() =>
      useThreadRefetch({
        stream: undefined,
        remoteId: "thread-a",
        runtime: f.runtime,
        connection,
      }),
    );
    await expect(result.current()).rejects.toThrow();
    expect(f.reloadMainThread).not.toHaveBeenCalled();
  },
);
it("uses the legacy reload only for an idle draft-free runtime without a controller", async () => {
  const f = fixture();
  f.composer.text = "";
  f.composer.attachments = [];
  const { result } = renderHook(() =>
    useThreadRefetch({
      stream: undefined,
      remoteId: "thread-a",
      runtime: f.runtime,
      connection,
    }),
  );
  await result.current();
  expect(f.reloadMainThread).toHaveBeenCalledTimes(1);
});

it("refuses to certify a same-id hydrate whose state request was 404 despite the SDK resolving with unchanged error", async () => {
  const f = fixture();
  f.snapshot.error = new Error("older initial rejection");
  jest
    .mocked(globalThis.fetch)
    .mockResolvedValue(new Response("{}", { status: 404 }));
  const { result } = renderHook(() =>
    useThreadRefetch({
      stream: f.stream,
      remoteId: "thread-a",
      runtime: f.runtime,
      connection,
    }),
  );
  await expect(result.current()).rejects.toThrow(
    "Thread state refresh failed.",
  );
  expect(hasSuccessfulThreadRefetch(f.stream)).toBe(false);
  expect(f.snapshot.error).toBeDefined();
});
it("never lets a matching 2xx conceal a concurrent state 404", async () => {
  const f = fixture();
  jest
    .mocked(globalThis.fetch)
    .mockResolvedValueOnce(new Response("{}", { status: 200 }))
    .mockResolvedValueOnce(new Response("{}", { status: 404 }))
    .mockResolvedValueOnce(new Response("{}", { status: 200 }));
  f.hydrate.mockImplementation(async () => {
    for (let i = 0; i < 3; i++) {
      const response = await getAgentServerFetch(connection)(
        `${connection.agentServerUrl}/threads/thread-a/state`,
      );
      await response.json();
    }
  });
  const { result } = renderHook(() =>
    useThreadRefetch({
      stream: f.stream,
      remoteId: "thread-a",
      runtime: f.runtime,
      connection,
    }),
  );
  await expect(result.current()).rejects.toThrow(
    "Thread state refresh failed.",
  );
  expect(hasSuccessfulThreadRefetch(f.stream)).toBe(false);
});
it("does not certify hydrate without observing a successful state response", async () => {
  const f = fixture();
  f.hydrate.mockResolvedValue(undefined);
  const { result } = renderHook(() =>
    useThreadRefetch({
      stream: f.stream,
      remoteId: "thread-a",
      runtime: f.runtime,
      connection,
    }),
  );
  await expect(result.current()).rejects.toThrow(
    "Thread state refresh failed.",
  );
  expect(hasSuccessfulThreadRefetch(f.stream)).toBe(false);
});
