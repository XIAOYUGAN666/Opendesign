import {
  type AgentServerConnection,
  type AgentServerControlPlane,
  type AgentServerLifecycleSnapshot,
  parseAgentServerConnection,
} from "@/app/_bootstrap/agent-server-control-plane";

type E2EAgentServerControlPlaneOptions = {
  readonly readinessDelayMs?: number;
};

function readReadinessDelayMs(
  options: E2EAgentServerControlPlaneOptions | undefined,
) {
  const explicitDelay = options?.readinessDelayMs;
  const markerDelay =
    explicitDelay === undefined && typeof window !== "undefined"
      ? Number(
          new URLSearchParams(window.location.search).get(
            "e2eReadinessDelayMs",
          ) ?? 0,
        )
      : 0;
  const delay = explicitDelay ?? markerDelay;
  return Number.isInteger(delay) && delay >= 0 && delay <= 10_000 ? delay : 0;
}

/**
 * A browser-only control-plane substitute for deterministic Playwright runs.
 *
 * This module is intentionally not a Tauri adapter and must only be selected
 * by the explicit, validated Next.js E2E environment. The Agent Server itself remains real;
 * this seam only supplies its already-running loopback connection.
 */
export function createE2eAgentServerControlPlane(
  agentServerUrl: unknown,
  options?: E2EAgentServerControlPlaneOptions,
): AgentServerControlPlane {
  const connection: AgentServerConnection = parseAgentServerConnection({
    agentServerUrl,
    assistantId: "agent",
  });

  const ready: AgentServerLifecycleSnapshot = {
    phase: "ready",
    connection,
  };
  const readinessDelayMs = readReadinessDelayMs(options);
  let snapshot: AgentServerLifecycleSnapshot =
    readinessDelayMs > 0 ? { phase: "starting" } : ready;
  const listeners = new Set<
    (nextSnapshot: AgentServerLifecycleSnapshot) => void
  >();
  const readinessTimer =
    readinessDelayMs > 0
      ? window.setTimeout(() => {
          snapshot = ready;
          for (const listener of listeners) listener(ready);
        }, readinessDelayMs)
      : undefined;

  return {
    async start() {
      return connection;
    },

    async getStatus() {
      return snapshot;
    },

    async stop() {
      if (readinessTimer !== undefined) window.clearTimeout(readinessTimer);
      // Playwright owns the fixture process group and will terminate it after
      // the suite. There is no local process for this browser seam to stop.
    },

    async subscribe(listener) {
      listeners.add(listener);
      listener(snapshot);
      return () => listeners.delete(listener);
    },
  };
}
