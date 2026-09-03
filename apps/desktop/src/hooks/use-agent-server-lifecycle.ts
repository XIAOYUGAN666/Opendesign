"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  type AgentServerConnection,
  type AgentServerErrorCategory,
  type AgentServerLifecycleClient,
  type AgentServerLifecycleSnapshot,
  type AgentServerPublicError,
  createAgentServerLifecycleClient,
  parseAgentServerPublicError,
} from "@/lib/agent-server/agent-server-lifecycle";

export type AgentServerLifecycleState =
  | { readonly phase: "selectingClient" }
  | { readonly phase: "booting" }
  | { readonly phase: "startingAgentServer" }
  | { readonly phase: "waitingForReadiness" }
  | {
      readonly phase: "ready";
      readonly connection: AgentServerConnection;
    }
  | { readonly phase: "failed"; readonly error: AgentServerPublicError };

export type UseAgentServerLifecycleResult = {
  readonly state: AgentServerLifecycleState;
  readonly retry: () => Promise<void>;
};

export type UseAgentServerLifecycleOptions = {
  readonly createClient?: () => Promise<AgentServerLifecycleClient>;
};

type RecoveryAttempt = {
  readonly operation: number;
  readonly promise: Promise<void>;
  readonly resolve: () => void;
  readonly reject: (error: AgentServerPublicError) => void;
  settled: boolean;
};

const INITIAL_STATE: AgentServerLifecycleState = { phase: "selectingClient" };

function createRecoveryAttempt(operation: number): RecoveryAttempt {
  let resolvePromise!: () => void;
  let rejectPromise!: (error: AgentServerPublicError) => void;
  const promise = new Promise<void>((resolve, reject) => {
    resolvePromise = resolve;
    rejectPromise = reject;
  });

  return {
    operation,
    promise,
    resolve: resolvePromise,
    reject: rejectPromise,
    settled: false,
  };
}

function resolveRecovery(attempt: RecoveryAttempt) {
  if (!attempt.settled) {
    attempt.settled = true;
    attempt.resolve();
  }
}

function rejectRecovery(
  attempt: RecoveryAttempt,
  error: AgentServerPublicError,
) {
  if (!attempt.settled) {
    attempt.settled = true;
    attempt.reject(error);
  }
}

function safeLifecycleError(
  value: unknown,
  fallbackCategory: AgentServerErrorCategory,
): AgentServerPublicError {
  try {
    return parseAgentServerPublicError(value);
  } catch {
    return {
      category: fallbackCategory,
      message: "The local Agent Server lifecycle failed.",
      retryable: true,
    };
  }
}

function stateFromSnapshot(
  snapshot: Exclude<AgentServerLifecycleSnapshot, { phase: "stopped" }>,
): Exclude<AgentServerLifecycleState, { phase: "selectingClient" }> {
  switch (snapshot.phase) {
    case "starting":
      return { phase: "startingAgentServer" };
    case "waitingForReadiness":
      return { phase: "waitingForReadiness" };
    case "ready":
      return { phase: "ready", connection: snapshot.connection };
    case "failed":
      return { phase: "failed", error: snapshot.error };
  }
}

const defaultClientFactory = () =>
  createAgentServerLifecycleClient({
    e2eEnabled: process.env.NEXT_PUBLIC_OPENDESIGN_E2E,
    e2eAgentServerUrl: process.env.NEXT_PUBLIC_OPENDESIGN_E2E_AGENT_SERVER_URL,
  });

export function useAgentServerLifecycle(
  options: UseAgentServerLifecycleOptions = {},
): UseAgentServerLifecycleResult {
  const [state, setState] = useState<AgentServerLifecycleState>(INITIAL_STATE);
  const mountedRef = useRef(false);
  const operationRef = useRef(0);
  const clientRef = useRef<AgentServerLifecycleClient | null>(null);
  const unsubscribeRef = useRef<(() => void) | null>(null);
  const startOperationRef = useRef<number | null>(null);
  const recoveryAttemptRef = useRef<RecoveryAttempt | null>(null);
  const createClientRef = useRef<() => Promise<AgentServerLifecycleClient>>(
    options.createClient ?? defaultClientFactory,
  );

  const commitSnapshot = useCallback(
    (snapshot: AgentServerLifecycleSnapshot) => {
      if (snapshot.phase === "stopped") {
        setState({ phase: "booting" });
        return;
      }

      setState(stateFromSnapshot(snapshot));
    },
    [],
  );

  const isCurrent = useCallback(
    (operation: number) =>
      mountedRef.current && operationRef.current === operation,
    [],
  );

  const onLifecycleSnapshot = useCallback(
    (snapshot: AgentServerLifecycleSnapshot) => {
      if (!mountedRef.current) return;

      const isIntermediateStartEvent =
        snapshot.phase === "starting" ||
        snapshot.phase === "waitingForReadiness";
      const recoveryAttempt = recoveryAttemptRef.current;
      const belongsToCurrentRecovery =
        recoveryAttempt !== null &&
        !recoveryAttempt.settled &&
        recoveryAttempt.operation === operationRef.current;

      if (belongsToCurrentRecovery) {
        if (
          snapshot.phase === "starting" ||
          snapshot.phase === "waitingForReadiness" ||
          snapshot.phase === "stopped"
        ) {
          commitSnapshot(snapshot);
          return;
        }

        operationRef.current += 1;
        commitSnapshot(snapshot);
        if (snapshot.phase === "ready") {
          resolveRecovery(recoveryAttempt);
        } else {
          rejectRecovery(recoveryAttempt, snapshot.error);
        }
        recoveryAttemptRef.current = null;
        return;
      }

      const belongsToCurrentStart =
        startOperationRef.current === operationRef.current;
      if (!isIntermediateStartEvent || !belongsToCurrentStart) {
        operationRef.current += 1;
      }
      commitSnapshot(snapshot);
    },
    [commitSnapshot],
  );

  const attachClient = useCallback(
    async (client: AgentServerLifecycleClient) => {
      clientRef.current = client;
      const unsubscribe = await client.subscribe(onLifecycleSnapshot);
      if (!mountedRef.current || clientRef.current !== client) {
        unsubscribe();
        return false;
      }

      unsubscribeRef.current?.();
      unsubscribeRef.current = unsubscribe;
      return true;
    },
    [onLifecycleSnapshot],
  );

  const startForOperation = useCallback(
    async (client: AgentServerLifecycleClient, operation: number) => {
      if (!isCurrent(operation)) return;

      setState({ phase: "startingAgentServer" });
      startOperationRef.current = operation;
      try {
        const connection = await client.start();
        if (isCurrent(operation)) {
          commitSnapshot({ phase: "ready", connection });
        }
      } catch (error) {
        if (isCurrent(operation)) {
          commitSnapshot({
            phase: "failed",
            error: safeLifecycleError(error, "spawnFailed"),
          });
        }
      } finally {
        if (startOperationRef.current === operation) {
          startOperationRef.current = null;
        }
      }
    },
    [commitSnapshot, isCurrent],
  );

  const queryAndMaybeStart = useCallback(
    async (client: AgentServerLifecycleClient) => {
      const operation = ++operationRef.current;
      try {
        const snapshot = await client.getStatus();
        if (!isCurrent(operation)) return;
        if (snapshot.phase === "stopped") {
          await startForOperation(client, operation);
          return;
        }
        commitSnapshot(snapshot);
      } catch (error) {
        if (isCurrent(operation)) {
          commitSnapshot({
            phase: "failed",
            error: safeLifecycleError(error, "serverExited"),
          });
        }
      }
    },
    [commitSnapshot, isCurrent, startForOperation],
  );

  const retry = useCallback((): Promise<void> => {
    const activeAttempt = recoveryAttemptRef.current;
    if (activeAttempt && !activeAttempt.settled) return activeAttempt.promise;

    const operation = ++operationRef.current;
    const attempt = createRecoveryAttempt(operation);
    recoveryAttemptRef.current = attempt;
    setState({ phase: "booting" });

    const executeRecovery = async () => {
      try {
        let client = clientRef.current;
        if (!client) {
          setState({ phase: "selectingClient" });
          client = await createClientRef.current();
          if (!isCurrent(operation)) return;
          const attached = await attachClient(client);
          if (!attached || !isCurrent(operation)) return;
        }

        const snapshot = await client.getStatus();
        if (!isCurrent(operation)) return;

        if (snapshot.phase === "ready") {
          commitSnapshot(snapshot);
          resolveRecovery(attempt);
          return;
        }

        if (
          snapshot.phase === "starting" ||
          snapshot.phase === "waitingForReadiness"
        ) {
          commitSnapshot(snapshot);
        } else {
          setState({ phase: "startingAgentServer" });
        }

        startOperationRef.current = operation;
        try {
          const connection = await client.start();
          if (isCurrent(operation)) {
            commitSnapshot({ phase: "ready", connection });
            resolveRecovery(attempt);
          }
        } catch (error) {
          if (isCurrent(operation)) {
            const safeError = safeLifecycleError(error, "spawnFailed");
            commitSnapshot({ phase: "failed", error: safeError });
            rejectRecovery(attempt, safeError);
          }
        } finally {
          if (startOperationRef.current === operation) {
            startOperationRef.current = null;
          }
        }
      } catch (error) {
        if (isCurrent(operation)) {
          const safeError = safeLifecycleError(error, "serverExited");
          commitSnapshot({ phase: "failed", error: safeError });
          rejectRecovery(attempt, safeError);
        }
      } finally {
        if (attempt.settled && recoveryAttemptRef.current === attempt) {
          recoveryAttemptRef.current = null;
        }
      }
    };

    void executeRecovery();
    return attempt.promise;
  }, [attachClient, commitSnapshot, isCurrent]);

  useEffect(() => {
    let active = true;
    mountedRef.current = true;
    const operation = ++operationRef.current;

    const bootstrap = async () => {
      try {
        const client = await createClientRef.current();
        if (!active || !isCurrent(operation)) return;
        setState({ phase: "booting" });
        const attached = await attachClient(client);
        if (!active || !attached) return;
        await queryAndMaybeStart(client);
      } catch (error) {
        if (active && mountedRef.current) {
          commitSnapshot({
            phase: "failed",
            error: safeLifecycleError(error, "serverExited"),
          });
        }
      }
    };

    void bootstrap();

    return () => {
      active = false;
      mountedRef.current = false;
      operationRef.current += 1;
      const pendingRecovery = recoveryAttemptRef.current;
      if (pendingRecovery && !pendingRecovery.settled) {
        rejectRecovery(pendingRecovery, {
          category: "serverExited",
          message: "The Agent Server lifecycle operation was cancelled.",
          retryable: true,
        });
        recoveryAttemptRef.current = null;
      }
      unsubscribeRef.current?.();
      unsubscribeRef.current = null;
      clientRef.current = null;
    };
  }, [attachClient, commitSnapshot, isCurrent, queryAndMaybeStart]);

  return { state, retry };
}
