import { invoke, isTauri } from "@tauri-apps/api/core";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { Client } from "@langchain/langgraph-sdk";
import {
  getAgentServerFetch,
  disposeAgentServerFetch,
} from "../../src/lib/backend/transport/http-transport";
import type { AgentServerConnection } from "../../src/lib/backend/lifecycle/agent-server-contract";
import { searchKnowledge } from "../../src/features/knowledge/knowledge-search-client";

const timings: number[] = [];
const controllers: AbortController[] = [];
const background: Promise<void>[] = [];
const report = async (result: object) => {
  await globalThis.fetch("/fixture/report", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(result),
  });
  await getCurrentWindow().close();
};

async function run() {
  if (!isTauri()) throw new Error("A real Tauri WebView is required.");
  const status = await invoke<{
    phase: string;
    connection: AgentServerConnection;
  }>("get_agent_server_status");
  if (status.phase !== "ready")
    throw new Error("Fixture lifecycle is not ready.");
  const connection = status.connection;
  const fetch = getAgentServerFetch(connection);
  const client = new Client<{ messages: { type: string; content: string }[] }>({
    apiUrl: connection.agentServerUrl,
    callerOptions: { fetch },
    defaultHeaders: { Authorization: `Bearer ${connection.uiAccessToken}` },
  });
  let events = 0;
  for (let index = 0; index < 6; index++) {
    const controller = new AbortController();
    controllers.push(controller);
    const response = await fetch(
      `${connection.agentServerUrl}/threads/thread-${index}/runs/stream`,
      {
        signal: controller.signal,
        headers: { accept: "text/event-stream" },
      },
    );
    const reader = response.body!.getReader();
    const first = await reader.read();
    if (first.done || !first.value.byteLength)
      throw new Error("SSE first event missing.");
    events++;
    background.push(
      (async () => {
        try {
          while (!(await reader.read()).done) events++;
        } catch (error) {
          if (!controller.signal.aborted) throw error;
        }
      })(),
    );
  }
  const started = performance.now();
  for (let index = 0; index < 20; index++) {
    const before = performance.now();
    const id = `thread-${index % 6}`;
    const [history, state] = await Promise.all([
      client.threads.getHistory(id, { limit: 20 }),
      client.threads.getState(id),
    ]);
    if (
      !Array.isArray(history) ||
      history[0]?.values?.messages?.[0]?.content !== "Fixture history" ||
      state.values?.messages?.[0]?.content !== "Fixture state"
    ) {
      throw new Error("History/state hydration payload mismatch.");
    }
    timings.push(performance.now() - before);
  }
  const totalMs = performance.now() - started;
  const binary = await fetch(`${connection.agentServerUrl}/binary`).then(
    (response) => response.arrayBuffer(),
  );
  const bytes = new Uint8Array(binary);
  if (
    bytes.length !== 150_003 ||
    bytes.some((byte, index) => byte !== index % 256)
  )
    throw new Error("Native binary roundtrip mismatch.");
  const knowledge = await searchKnowledge(
    connection,
    "diagnostics",
    { query: "胶合木", mode: "lexical" },
    new AbortController().signal,
  );
  if (knowledge.result.query !== "胶合木" || knowledge.timings_ms.total !== 10)
    throw new Error("Native knowledge search roundtrip mismatch.");
  for (const controller of controllers) controller.abort();
  await Promise.all(background);
  disposeAgentServerFetch(connection);
  const sorted = [...timings].sort((a, b) => a - b);
  await report({
    passed: true,
    engine: navigator.userAgent,
    native: isTauri(),
    streams: 6,
    historySwitches: timings.length,
    historyAndStateReads: timings.length * 2,
    events,
    binaryBytes: bytes.length,
    knowledgeRoundtrip: true,
    totalMs,
    p50Ms: sorted[Math.floor(sorted.length * 0.5)],
    p95Ms: sorted[Math.floor(sorted.length * 0.95)],
    maxMs: Math.max(...timings),
    timingsMs: timings,
  });
}

void run().catch(async (error: unknown) => {
  for (const controller of controllers) controller.abort();
  await report({
    passed: false,
    category: error instanceof Error ? error.name : "UnknownError",
  });
});
