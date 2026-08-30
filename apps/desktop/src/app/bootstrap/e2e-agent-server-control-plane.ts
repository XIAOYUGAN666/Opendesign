import {
  type AgentServerConnection,
  type AgentServerControlPlane,
  type AgentServerLifecycleSnapshot,
  parseAgentServerConnection,
} from "@/app/bootstrap/agent-server-control-plane";

/**
 * A browser-only control-plane substitute for deterministic Playwright runs.
 *
 * This module is intentionally not a Tauri adapter and must only be selected
 * by the `e2e` Vite mode in `main.tsx`. The Agent Server itself remains real;
 * this seam only supplies its already-running loopback connection.
 */
export function createE2eAgentServerControlPlane(
  agentServerUrl: unknown,
): AgentServerControlPlane {
  const connection: AgentServerConnection = parseAgentServerConnection({
    agentServerUrl,
    assistantId: "agent",
  });

  const ready: AgentServerLifecycleSnapshot = {
    phase: "ready",
    connection,
  };

  return {
    async start() {
      return connection;
    },

    async getStatus() {
      return ready;
    },

    async stop() {
      // Playwright owns the fixture process group and will terminate it after
      // the suite. There is no local process for this browser seam to stop.
    },

    async subscribe(listener) {
      listener(ready);
      return () => undefined;
    },
  };
}
