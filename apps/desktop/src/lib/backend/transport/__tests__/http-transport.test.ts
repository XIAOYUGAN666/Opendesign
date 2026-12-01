import { invoke, isTauri } from "@tauri-apps/api/core";
import { transferableAbortController } from "node:util";
import { Client } from "@langchain/langgraph-sdk";
import {
  getAgentServerFetch,
  disposeAgentServerFetch,
  abortAgentServerReads,
  observeAgentServerResponses,
} from "@/lib/backend/transport/http-transport";

jest.mock("@tauri-apps/api/core", () => ({
  invoke: jest.fn(),
  isTauri: jest.fn(),
}));
const native = jest.mocked(invoke);
const connection = {
  agentServerUrl: "http://127.0.0.1:2024",
  assistantId: "agent" as const,
  uiAccessToken: "test-token",
};
const head = {
  status: 409,
  statusText: "Conflict",
  headers: [["content-type", "application/octet-stream"]],
  url: `${connection.agentServerUrl}/threads/a/state`,
};
beforeEach(() => {
  jest.mocked(isTauri).mockReturnValue(true);
  native.mockReset();
});
afterEach(() => disposeAgentServerFetch(connection));
function fixture(chunks: number[][] = [[0, 255, 128], []]) {
  native.mockImplementation(async (command) => {
    if (command === "create_agent_http_request")
      return { requestId: "request-1" };
    if (command === "send_agent_http_request") return head;
    if (command === "read_agent_http_body")
      return new Uint8Array(chunks.shift() ?? []).buffer;
  });
}
it("preserves HTTP errors, binary bytes, URL and backpressure through standard Response", async () => {
  fixture();
  const response = await getAgentServerFetch(connection)(head.url);
  expect(response.status).toBe(409);
  expect(response.url).toBe(head.url);
  expect(
    native.mock.calls.filter(([c]) => c === "read_agent_http_body"),
  ).toHaveLength(0);
  expect([...new Uint8Array(await response.arrayBuffer())]).toEqual([
    0, 255, 128,
  ]);
});
it("cancels a native request created after the AbortSignal fires", async () => {
  let finish!: (value: unknown) => void;
  native.mockImplementation((command) =>
    command === "create_agent_http_request"
      ? new Promise((resolve) => {
          finish = resolve;
        })
      : Promise.resolve(undefined),
  );
  const controller = transferableAbortController();
  const request = getAgentServerFetch(connection)(head.url, {
    signal: controller.signal,
  });
  await new Promise((resolve) => setTimeout(resolve, 0));
  controller.abort();
  await expect(request).rejects.toMatchObject({ name: "AbortError" });
  finish({ requestId: "request-1" });
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(native).toHaveBeenCalledWith("cancel_agent_http_request", {
    input: { requestId: "request-1" },
  });
  expect(native.mock.calls.some(([c]) => c === "send_agent_http_request")).toBe(
    false,
  );
});
it("aborts a response reader and releases the native request on body cancellation", async () => {
  fixture();
  const response = await getAgentServerFetch(connection)(head.url);
  await response.body!.cancel();
  expect(native).toHaveBeenCalledWith("cancel_agent_http_request", {
    input: { requestId: "request-1" },
  });
});
it("keeps identity stable, scopes credentials and delegates browser fetch", async () => {
  const active = getAgentServerFetch(connection);
  expect(getAgentServerFetch({ ...connection })).toBe(active);
  expect(
    getAgentServerFetch({ ...connection, uiAccessToken: "other" }),
  ).not.toBe(active);
  disposeAgentServerFetch({ ...connection, uiAccessToken: "other" });
  disposeAgentServerFetch(connection);
  jest.mocked(isTauri).mockReturnValue(false);
  const original = globalThis.fetch;
  const fetchMock = jest.fn().mockResolvedValue(new Response("browser"));
  globalThis.fetch = fetchMock;
  try {
    expect(await (await getAgentServerFetch(connection)(head.url)).text()).toBe(
      "browser",
    );
    expect(native).not.toHaveBeenCalled();
  } finally {
    globalThis.fetch = original;
  }
});
it("deadline cancellation affects finite reads but leaves active streams and mutations alone", async () => {
  fixture();
  const read = await getAgentServerFetch(connection)(head.url);
  const stream = await getAgentServerFetch(connection)(
    `${connection.agentServerUrl}/threads/a/runs/stream`,
    { method: "POST" },
  );
  const mutation = await getAgentServerFetch(connection)(
    `${connection.agentServerUrl}/threads`,
    { method: "POST", body: "{}" },
  );
  abortAgentServerReads(connection, "a");
  await expect(read.text()).rejects.toMatchObject({ name: "AbortError" });
  await stream.body!.cancel();
  await mutation.body!.cancel();
});
it("passes Request headers and binary request bodies without interpreting them", async () => {
  fixture();
  const response = await getAgentServerFetch(connection)(
    new Request(head.url, {
      method: "POST",
      headers: { "X-Test": "yes" },
      body: new Uint8Array([0, 255, 128]),
    }),
  );
  expect(native).toHaveBeenCalledWith("create_agent_http_request", {
    input: expect.objectContaining({
      expectedOrigin: connection.agentServerUrl,
      expectedUiAccessToken: connection.uiAccessToken,
      method: "POST",
      pathAndQuery: "/threads/a/state",
      headers: [["x-test", "yes"]],
      bodyBase64: "AP+A",
    }),
  });
  await response.body!.cancel();
});
it.each([204, 205, 304])(
  "releases a bodyless %s response without reading",
  async (status) => {
    fixture();
    native.mockImplementation(async (command) =>
      command === "create_agent_http_request"
        ? { requestId: "request-1" }
        : command === "send_agent_http_request"
          ? { ...head, status, statusText: "" }
          : undefined,
    );
    const response = await getAgentServerFetch(connection)(head.url);
    expect(response.body).toBeNull();
    expect(native.mock.calls.some(([c]) => c === "read_agent_http_body")).toBe(
      false,
    );
    expect(native).toHaveBeenCalledWith("cancel_agent_http_request", {
      input: { requestId: "request-1" },
    });
  },
);
it.each(["send_agent_http_request", "read_agent_http_body"])(
  "aborts promptly during %s",
  async (blocked) => {
    fixture();
    const implementation = native.getMockImplementation()!;
    let entered!: () => void;
    const waiting = new Promise<void>((resolve) => {
      entered = resolve;
    });
    native.mockImplementation((command, args) => {
      if (command === blocked) {
        entered();
        return new Promise(() => {});
      }
      return implementation(command, args);
    });
    const controller = transferableAbortController();
    const response = getAgentServerFetch(connection)(head.url, {
      signal: controller.signal,
    });
    const operation =
      blocked === "read_agent_http_body"
        ? response.then((value) => value.text())
        : response;
    await waiting;
    controller.abort();
    await expect(operation).rejects.toMatchObject({ name: "AbortError" });
    expect(native).toHaveBeenCalledWith("cancel_agent_http_request", {
      input: { requestId: "request-1" },
    });
  },
);
it("rejects malformed native JSON and never falls back to browser HTTP", async () => {
  const browserFetch = jest.spyOn(globalThis, "fetch");
  native.mockResolvedValue({ requestId: 123, secret: "sensitive" });
  try {
    await expect(getAgentServerFetch(connection)(head.url)).rejects.toThrow(
      "Agent HTTP transport unavailable.",
    );
    expect(browserFetch).not.toHaveBeenCalled();
  } finally {
    browserFetch.mockRestore();
  }
});
it.each(["/threads/a/state", "/threads/a", "/threads/a/execution/end"])(
  "aborts browser reads scoped to their thread while preserving other threads: %s",
  async (path) => {
    jest.mocked(isTauri).mockReturnValue(false);
    const signals: AbortSignal[] = [];
    const browserFetch = jest
      .spyOn(globalThis, "fetch")
      .mockImplementation(async (_input, init) => {
        signals.push(init!.signal!);
        return new Response(
          new ReadableStream({ pull: () => new Promise(() => {}) }),
        );
      });
    try {
      const fetch = getAgentServerFetch(connection);
      const first = await fetch(`${connection.agentServerUrl}${path}`);
      const second = await fetch(
        `${connection.agentServerUrl}/threads/b/state`,
      );
      const reading = first.text();
      abortAgentServerReads(connection, "a");
      await expect(reading).rejects.toMatchObject({ name: "AbortError" });
      expect(signals[0].aborted).toBe(true);
      expect(signals[1].aborted).toBe(false);
      await second.body!.cancel();
      expect(native).not.toHaveBeenCalled();
    } finally {
      browserFetch.mockRestore();
    }
  },
);
it.each([true, false])(
  "observes 404 response heads without decoding or changing SDK responses (native=%s)",
  async (nativeRuntime) => {
    jest.mocked(isTauri).mockReturnValue(nativeRuntime);
    fixture();
    const implementation = native.getMockImplementation()!;
    native.mockImplementation((command, args) =>
      command === "send_agent_http_request"
        ? Promise.resolve({ ...head, status: 404, statusText: "Not Found" })
        : implementation(command, args),
    );
    const browser = jest
      .spyOn(globalThis, "fetch")
      .mockImplementation(
        async () => new Response("missing-thread", { status: 404 }),
      );
    const listener = jest.fn();
    const unrelated = jest.fn();
    const otherConnection = {
      ...connection,
      uiAccessToken: "another-ui-token",
    };
    const unsubscribe = observeAgentServerResponses(connection, listener);
    const stopOther = observeAgentServerResponses(otherConnection, unrelated);
    try {
      const response = await getAgentServerFetch(connection)(
        `${connection.agentServerUrl}/threads/a/state?check=true`,
      );
      expect(response.status).toBe(404);
      expect(listener).toHaveBeenCalledWith({
        path: "/threads/a/state",
        method: "GET",
        status: 404,
      });
      expect(Object.keys(listener.mock.calls[0]![0]).sort()).toEqual([
        "method",
        "path",
        "status",
      ]);
      expect(unrelated).not.toHaveBeenCalled();
      expect(
        native.mock.calls.some(
          ([command]) => command === "read_agent_http_body",
        ),
      ).toBe(false);
      await response.body!.cancel();
      unsubscribe();
      const again = await getAgentServerFetch(connection)(
        `${connection.agentServerUrl}/threads/a/state`,
      );
      await again.body!.cancel();
      expect(listener).toHaveBeenCalledTimes(1);
    } finally {
      unsubscribe();
      stopOther();
      disposeAgentServerFetch(otherConnection);
      browser.mockRestore();
    }
  },
);
it("releases every empty 202 native handle across 130 official SDK run cancellations", async () => {
  const active = new Set<string>();
  let sequence = 0;
  native.mockImplementation(async (command, args) => {
    if (command === "create_agent_http_request") {
      if (active.size >= 128)
        throw { category: "capacityExceeded", retryable: true };
      const requestId = `cancel-${++sequence}`;
      active.add(requestId);
      return { requestId };
    }
    if (command === "send_agent_http_request")
      return {
        ...head,
        status: 202,
        statusText: "Accepted",
        headers: [["Content-Length", "0"]],
      };
    if (command === "cancel_agent_http_request")
      active.delete((args as { input: { requestId: string } }).input.requestId);
    if (command === "read_agent_http_body")
      throw new Error("An empty body needs no native read");
  });
  const client = new Client({
    apiUrl: connection.agentServerUrl,
    apiKey: null,
    callerOptions: { fetch: getAgentServerFetch(connection), maxRetries: 0 },
  });
  for (let index = 0; index < 130; index++)
    await client.runs.cancel("thread-a", `run-${index}`);
  expect(sequence).toBe(130);
  expect(active.size).toBe(0);
  expect(
    native.mock.calls.filter(
      ([command]) => command === "cancel_agent_http_request",
    ),
  ).toHaveLength(130);
  expect(
    native.mock.calls.some(([command]) => command === "read_agent_http_body"),
  ).toBe(false);
});
it.each([200, 202])(
  "keeps a standard empty body for content-length zero status %s while releasing native IO",
  async (status) => {
    fixture();
    const implementation = native.getMockImplementation()!;
    native.mockImplementation((command, args) =>
      command === "send_agent_http_request"
        ? Promise.resolve({
            ...head,
            status,
            statusText: "",
            headers: [["content-length", "0"]],
          })
        : implementation(command, args),
    );
    const response = await getAgentServerFetch(connection)(head.url);
    expect(response.status).toBe(status);
    expect(response.body).not.toBeNull();
    expect(response.headers.get("content-length")).toBe("0");
    expect(await response.text()).toBe("");
    expect(native).toHaveBeenCalledWith("cancel_agent_http_request", {
      input: { requestId: "request-1" },
    });
    expect(
      native.mock.calls.some(([command]) => command === "read_agent_http_body"),
    ).toBe(false);
  },
);
it.each([204, 205, 304])(
  "returns a browser status %s response unchanged even if the host exposes a body",
  async (status) => {
    jest.mocked(isTauri).mockReturnValue(false);
    const raw = {
      status,
      headers: new Headers(),
      body: new ReadableStream(),
    } as Response;
    const browser = jest.spyOn(globalThis, "fetch").mockResolvedValue(raw);
    try {
      const response = await getAgentServerFetch(connection)(head.url, {
        method: "POST",
      });
      expect(response).toBe(raw);
      const signal = browser.mock.calls[0]![1]!.signal!;
      disposeAgentServerFetch(connection);
      expect(signal.aborted).toBe(false);
    } finally {
      browser.mockRestore();
    }
  },
);
it("preserves a nonempty browser 303 response body", async () => {
  jest.mocked(isTauri).mockReturnValue(false);
  const browser = jest
    .spyOn(globalThis, "fetch")
    .mockResolvedValue(new Response("redirect detail", { status: 303 }));
  try {
    expect(await (await getAgentServerFetch(connection)(head.url)).text()).toBe(
      "redirect detail",
    );
  } finally {
    browser.mockRestore();
  }
});
