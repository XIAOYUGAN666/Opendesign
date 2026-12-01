type ConnectionState<Connection> =
  | { phase: "ready"; connection: Connection }
  | { phase: "failed"; error: { retryable: boolean } }
  | {
      phase:
        | "stopped"
        | "selectingClient"
        | "booting"
        | "startingAgentServer"
        | "startingApiServer"
        | "waitingForReadiness";
    };

export type ConnectionAvailability<Connection> =
  | { phase: "connecting" }
  | { phase: "ready"; connection: Connection }
  | { phase: "unavailable"; retry?: () => void };

export function getConnectionAvailability<Connection>(
  runtime:
    | { state: ConnectionState<Connection>; retry: () => Promise<unknown> }
    | undefined,
): ConnectionAvailability<Connection> {
  if (!runtime) return { phase: "unavailable" };
  const { state } = runtime;
  if (state.phase === "ready") {
    return { phase: "ready", connection: state.connection };
  }
  if (state.phase !== "failed") return { phase: "connecting" };
  return state.error.retryable
    ? {
        phase: "unavailable",
        retry: () => void runtime.retry().catch(() => undefined),
      }
    : { phase: "unavailable" };
}
