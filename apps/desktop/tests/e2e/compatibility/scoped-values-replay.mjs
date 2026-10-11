// Reproduce the published SDK's overlapping SSE replay without application UI.
// This gate intentionally fails until scoped values cannot roll back on replay.
import assert from "node:assert/strict";
import {
  ProtocolSseTransportAdapter,
  ThreadStream,
} from "@langchain/langgraph-sdk/client";
import { messagesProjection } from "@langchain/langgraph-sdk/stream";

const namespace = ["tools:execution"];
const input = { type: "human", id: "input", content: "inspect" };
const answer = { type: "ai", id: "answer", content: "public observation" };
const event = (id, messages) => ({
  type: "event",
  event_id: id,
  seq: id === "initial" ? 1 : 2,
  method: "values",
  params: { namespace, data: { messages } },
});
const initial = event("initial", [input]);
const completed = event("completed", [input, answer]);
const encoder = new TextEncoder();
const chunk = (value) => encoder.encode(`data: ${JSON.stringify(value)}\n\n`);
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
let calls = 0;
let first;
let entered;
const rotating = new Promise((resolve) => {
  entered = resolve;
});
const fetch = async () => {
  if (++calls === 1) {
    return new Response(
      new ReadableStream({
        start(controller) {
          first = controller;
          controller.enqueue(chunk(initial));
        },
      }),
      { headers: { "content-type": "text/event-stream" } },
    );
  }
  entered();
  // The new subscription is registered while the covering SSE opens.
  await delay(30);
  first.enqueue(chunk(completed));
  await delay(30);
  return new Response(
    new ReadableStream({
      start(controller) {
        controller.enqueue(chunk(initial));
        controller.enqueue(chunk(completed));
      },
    }),
    { headers: { "content-type": "text/event-stream" } },
  );
};
const thread = new ThreadStream(
  new ProtocolSseTransportAdapter({
    apiUrl: "http://fixture.invalid",
    threadId: "fixture",
    fetch,
    maxReconnectAttempts: 0,
    streamIdleReconnect: 0,
  }),
  { assistantId: "fixture" },
);
let messages = [];
let projection;
let drain;
try {
  const root = await thread.subscribe({
    channels: ["values"],
    namespaces: [[]],
    depth: 1,
  });
  drain = (async () => {
    for await (const event of root) {
      void event;
    }
  })();
  await delay(20);
  // Pin the same exact namespace depth as assistant-ui's official projection.
  const scoped = new Proxy(thread, {
    get(target, key) {
      if (key === "subscribe")
        return (params) => target.subscribe({ ...params, depth: 0 });
      const value = Reflect.get(target, key, target);
      return typeof value === "function" ? value.bind(target) : value;
    },
  });
  projection = messagesProjection(namespace).open({
    thread: scoped,
    rootBus: { channels: [], trySeedFromHistory: async () => false },
    store: {
      setValue(value) {
        messages = value;
      },
    },
  });
  await rotating;
  await delay(150);
  console.log(`Expected 2 scoped messages; received ${messages.length}.`);
} finally {
  await projection?.dispose();
  await thread.close();
  await drain;
}
assert.equal(
  messages.length,
  2,
  "Completed scoped transcript rolled back during overlapping SSE replay",
);
