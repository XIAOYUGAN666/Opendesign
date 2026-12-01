import { invoke, isTauri } from "@tauri-apps/api/core";
import Ajv2020 from "ajv/dist/2020";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import type {
  AgentHttpCreateInput,
  AgentHttpCreated,
  AgentHttpResponseHead,
  AgentHttpPublicError,
} from "./http-transport-contract.generated";
import schema from "./http-transport.schema.generated.json";

const ajv = new Ajv2020({ strict: false, validateFormats: false });
ajv.addSchema(schema, "agent-http");
const validators = new Map<string, ReturnType<typeof ajv.compile>>();
function parse<T>(name: string, value: unknown): T {
  let validate = validators.get(name);
  if (!validate) {
    validate = ajv.compile({ $ref: `agent-http#/$defs/${name}` });
    validators.set(name, validate);
  }
  if (!validate(value))
    throw new TypeError("Invalid Agent HTTP transport contract.");
  return value as T;
}
function safeError(value: unknown): Error {
  try {
    const safe = parse<AgentHttpPublicError>("AgentHttpPublicError", value);
    return Object.assign(new TypeError("Agent HTTP transport failed."), safe);
  } catch {
    return new TypeError("Agent HTTP transport unavailable.");
  }
}
type Pending = { path: string; readOnly: boolean; abort: () => void };
export type AgentServerResponseMetadata = {
  readonly path: string;
  readonly method: string;
  readonly status: number;
};
type Transport = {
  fetch: typeof fetch;
  pending: Set<Pending>;
  disposed: boolean;
  observers: Set<(response: AgentServerResponseMetadata) => void>;
};
function notifyResponse(
  transport: Transport,
  response: AgentServerResponseMetadata,
): void {
  for (const observer of transport.observers) {
    try {
      observer(response);
    } catch {
      /* Observers cannot alter fetch semantics. */
    }
  }
}
const transports = new Map<string, Transport>();
function key(connection: AgentServerConnection) {
  return JSON.stringify([
    connection.agentServerUrl,
    connection.assistantId,
    connection.uiAccessToken,
  ]);
}
function finiteRead(method: string, path: string) {
  return (
    (method === "GET" && !/\/(stream|join)(\/|$)/u.test(path)) ||
    (method === "POST" &&
      (/^\/threads\/search$/u.test(path) ||
        /^\/threads\/[^/]+\/history$/u.test(path)))
  );
}
const abortError = () =>
  new DOMException("The operation was aborted.", "AbortError");

function withResponseUrl(response: Response, url: string): Response {
  const clone = response.clone.bind(response);
  Object.defineProperty(response, "url", { value: url });
  Object.defineProperty(response, "clone", {
    value: () => withResponseUrl(clone(), url),
  });
  return response;
}

async function browserFetch(
  transport: Transport,
  input: RequestInfo | URL,
  init?: RequestInit,
): Promise<Response> {
  const source = input instanceof Request ? input : undefined;
  const path = new URL(source?.url ?? String(input)).pathname;
  const method = (init?.method ?? source?.method ?? "GET").toUpperCase();
  const headers = new Headers(init?.headers ?? source?.headers);
  const readOnly =
    !headers.get("accept")?.includes("text/event-stream") &&
    finiteRead(method, path);
  const controller = new AbortController();
  const signal = init?.signal ?? source?.signal;
  let bodyController: ReadableStreamDefaultController<Uint8Array> | undefined;
  let reader: ReadableStreamDefaultReader<Uint8Array> | undefined;
  let responseBody: ReadableStream<Uint8Array> | null | undefined;
  let rejectAbort!: (reason: unknown) => void;
  const aborted = new Promise<never>((_, reject) => {
    rejectAbort = reject;
  });
  void aborted.catch(() => {});
  const cleanup = () => {
    transport.pending.delete(pending);
    signal?.removeEventListener("abort", abort);
  };
  const abort = () => {
    controller.abort();
    const error = abortError();
    rejectAbort(error);
    bodyController?.error(error);
    void (reader ? reader.cancel() : responseBody?.cancel())?.catch(() => {});
    cleanup();
  };
  const pending: Pending = { path, readOnly, abort };
  transport.pending.add(pending);
  signal?.addEventListener("abort", abort, { once: true });
  if (signal?.aborted) abort();
  try {
    if (controller.signal.aborted) throw abortError();
    const response = await Promise.race([
      globalThis
        .fetch(input, { ...init, signal: controller.signal })
        .then((value) => {
          notifyResponse(transport, { path, method, status: value.status });
          responseBody = value.body;
          if (controller.signal.aborted)
            void responseBody?.cancel().catch(() => {});
          return value;
        }),
      aborted,
    ]);
    if (
      method === "HEAD" ||
      [204, 205, 304].includes(response.status) ||
      !response.body ||
      response.headers.get("content-length") === "0"
    ) {
      cleanup();
      return response;
    }
    const body = new ReadableStream<Uint8Array>(
      {
        start(value) {
          bodyController = value;
        },
        async pull(value) {
          try {
            reader ??= response.body!.getReader();
            const chunk = await Promise.race([reader.read(), aborted]);
            if (controller.signal.aborted) return;
            if (chunk.done) {
              value.close();
              cleanup();
            } else value.enqueue(chunk.value);
          } catch (error) {
            if (!controller.signal.aborted) value.error(error);
            cleanup();
          }
        },
        async cancel(reason) {
          cleanup();
          await (reader
            ? reader.cancel(reason)
            : response.body!.cancel(reason));
        },
      },
      { highWaterMark: 0 },
    );
    return withResponseUrl(
      new Response(body, {
        status: response.status,
        statusText: response.statusText,
        headers: response.headers,
      }),
      response.url,
    );
  } catch (error) {
    cleanup();
    throw error;
  }
}

/** Stable credential-scoped fetch. Only the connection lifecycle owner disposes it. */
export function getAgentServerFetch(
  connection: AgentServerConnection,
): typeof fetch {
  const identity = key(connection);
  const existing = transports.get(identity);
  if (existing) return existing.fetch;
  const native = isTauri();
  const transport: Transport = {
    pending: new Set(),
    disposed: false,
    observers: new Set(),
    fetch: undefined!,
  };
  transport.fetch = async (input, init) => {
    if (transport.disposed) throw abortError();
    if (!native) return browserFetch(transport, input, init);
    const request = new Request(input, init);
    const url = new URL(request.url);
    if (
      url.origin !== new URL(connection.agentServerUrl).origin ||
      url.username ||
      url.password ||
      url.hash
    ) {
      throw new TypeError("Invalid Agent HTTP request destination.");
    }
    let requestId: string | undefined;
    let cancelled = false;
    let finished = false;
    let streamController:
      ReadableStreamDefaultController<Uint8Array> | undefined;
    let rejectAbort!: (reason: unknown) => void;
    const aborted = new Promise<never>((_, reject) => {
      rejectAbort = reject;
    });
    void aborted.catch(() => {});
    let nativeCancellation: Promise<void> | undefined;
    const cancelNative = () => {
      if (!requestId) return Promise.resolve();
      nativeCancellation ??= invoke<void>("cancel_agent_http_request", {
        input: { requestId },
      }).catch(() => {});
      return nativeCancellation;
    };
    const cleanup = () => {
      finished = true;
      request.signal.removeEventListener("abort", abort);
      transport.pending.delete(pending);
    };
    const abort = () => {
      if (finished || cancelled) return;
      cancelled = true;
      const error = abortError();
      rejectAbort(error);
      streamController?.error(error);
      void cancelNative();
      cleanup();
    };
    const pending: Pending = {
      path: url.pathname,
      readOnly:
        !request.headers.get("accept")?.includes("text/event-stream") &&
        finiteRead(request.method, url.pathname),
      abort,
    };
    transport.pending.add(pending);
    request.signal.addEventListener("abort", abort, { once: true });
    const race = <T>(operation: Promise<T>): Promise<T> =>
      Promise.race([operation, aborted]);
    if (request.signal.aborted) abort();
    try {
      if (cancelled) throw abortError();
      const bytes = request.body
        ? new Uint8Array(await race(request.arrayBuffer()))
        : undefined;
      let bodyBase64: string | undefined;
      if (bytes) {
        let binary = "";
        for (let offset = 0; offset < bytes.length; offset += 32768)
          binary += String.fromCharCode(
            ...bytes.subarray(offset, offset + 32768),
          );
        bodyBase64 = btoa(binary);
      }
      const createInput: AgentHttpCreateInput = {
        expectedOrigin: new URL(connection.agentServerUrl).origin,
        expectedUiAccessToken: connection.uiAccessToken,
        method: request.method,
        pathAndQuery: `${url.pathname}${url.search}`,
        headers: [...request.headers.entries()],
        ...(bodyBase64 === undefined ? {} : { bodyBase64 }),
      };
      parse("AgentHttpCreateInput", createInput);
      const created = invoke<unknown>("create_agent_http_request", {
        input: createInput,
      }).then((value) => {
        requestId = parse<AgentHttpCreated>(
          "AgentHttpCreated",
          value,
        ).requestId;
        if (cancelled) void cancelNative();
      });
      await race(created);
      const requestInput = parse("AgentHttpRequestInput", { requestId });
      const head = parse<AgentHttpResponseHead>(
        "AgentHttpResponseHead",
        await race(invoke("send_agent_http_request", { input: requestInput })),
      );
      notifyResponse(transport, {
        path: url.pathname,
        method: request.method,
        status: head.status,
      });
      if (cancelled) throw abortError();
      const bodyless =
        request.method === "HEAD" || [204, 205, 304].includes(head.status);
      const responseHeaders = new Headers(head.headers);
      const emptyBody = responseHeaders.get("content-length") === "0";
      const body = bodyless
        ? null
        : emptyBody
          ? new Uint8Array()
          : new ReadableStream<Uint8Array>(
              {
                start(controller) {
                  streamController = controller;
                },
                async pull(controller) {
                  try {
                    const chunk = await race(
                      invoke<unknown>("read_agent_http_body", {
                        input: requestInput,
                      }),
                    );
                    if (
                      !(chunk instanceof ArrayBuffer) ||
                      chunk.byteLength > 65536
                    )
                      throw new TypeError("Invalid Agent HTTP body.");
                    if (cancelled) return;
                    if (chunk.byteLength === 0) {
                      controller.close();
                      await cancelNative();
                      cleanup();
                    } else controller.enqueue(new Uint8Array(chunk));
                  } catch (error) {
                    if (!cancelled) {
                      controller.error(safeError(error));
                      void cancelNative();
                      cleanup();
                    }
                  }
                },
                async cancel() {
                  cancelled = true;
                  rejectAbort(abortError());
                  cleanup();
                  await cancelNative();
                },
              },
              { highWaterMark: 0 },
            );
      const response = new Response(body, {
        status: head.status,
        statusText: head.statusText,
        headers: responseHeaders,
      });
      withResponseUrl(response, head.url);
      if (bodyless || emptyBody) {
        await cancelNative();
        cleanup();
      }
      return response;
    } catch (error) {
      void cancelNative();
      cleanup();
      if (cancelled) throw abortError();
      throw safeError(error);
    }
  };
  transports.set(identity, transport);
  return transport.fetch;
}

/** Cancels finite control/state/history reads, never run streams or writes. */
export function abortAgentServerReads(
  connection: AgentServerConnection,
  threadId?: string,
): void {
  for (const request of transports.get(key(connection))?.pending ?? []) {
    if (
      request.readOnly &&
      (!threadId ||
        request.path === `/threads/${encodeURIComponent(threadId)}` ||
        request.path.startsWith(`/threads/${encodeURIComponent(threadId)}/`) ||
        request.path ===
          `/threads/${encodeURIComponent(threadId)}/execution/end`)
    )
      request.abort();
  }
}

/** Observes response heads only; SDK decoding and status handling remain unchanged. */
export function observeAgentServerResponses(
  connection: AgentServerConnection,
  listener: (response: AgentServerResponseMetadata) => void,
): () => void {
  getAgentServerFetch(connection);
  const transport = transports.get(key(connection))!;
  transport.observers.add(listener);
  return () => {
    transport.observers.delete(listener);
  };
}

export function disposeAgentServerFetch(
  connection: AgentServerConnection,
): void {
  const identity = key(connection);
  const transport = transports.get(identity);
  if (!transport) return;
  transport.disposed = true;
  transport.observers.clear();
  for (const request of transport.pending) request.abort();
  transports.delete(identity);
}
