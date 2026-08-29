import {
  type PropsWithChildren,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  type AgentServerConnection,
  type AgentServerControlPlane,
  type AgentServerErrorCategory,
  type AgentServerLifecycleSnapshot,
  type AgentServerPublicError,
  parseAgentServerPublicError,
} from "@/app/bootstrap/agent-server-control-plane";
import {
  DesktopBootstrapContext,
  type DesktopBootstrapState,
} from "@/app/bootstrap/desktop-bootstrap-context";

type DesktopBootstrapProviderProps = PropsWithChildren<{
  readonly controlPlane: AgentServerControlPlane;
}>;

type BootstrapModel = {
  readonly state: DesktopBootstrapState;
  readonly lastReadyConnection?: AgentServerConnection;
};

type RecoveryAttempt = {
  readonly operation: number;
  readonly promise: Promise<void>;
  readonly resolve: () => void;
  readonly reject: (error: AgentServerPublicError) => void;
  settled: boolean;
};

const INITIAL_MODEL: BootstrapModel = { state: { phase: "booting" } };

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

function safeControlPlaneError(
  value: unknown,
  fallbackCategory: AgentServerErrorCategory,
): AgentServerPublicError {
  try {
    return parseAgentServerPublicError(value);
  } catch {
    return {
      category: fallbackCategory,
      message: "The local Agent Server control plane failed.",
      retryable: true,
    };
  }
}

function stateFromSnapshot(
  snapshot: Exclude<AgentServerLifecycleSnapshot, { phase: "stopped" }>,
): DesktopBootstrapState {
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

export function DesktopBootstrapProvider({
  children,
  controlPlane,
}: DesktopBootstrapProviderProps) {
  const [model, setModel] = useState<BootstrapModel>(INITIAL_MODEL);
  const mountedRef = useRef(false);
  const operationRef = useRef(0);
  const startOperationRef = useRef<number | null>(null);
  const recoveryAttemptRef = useRef<RecoveryAttempt | null>(null);

  const commitSnapshot = useCallback(
    (snapshot: AgentServerLifecycleSnapshot) => {
      if (snapshot.phase === "stopped") {
        setModel((current) => ({
          ...current,
          state: { phase: "booting" },
        }));
        return;
      }

      if (snapshot.phase === "ready") {
        setModel({
          state: stateFromSnapshot(snapshot),
          lastReadyConnection: snapshot.connection,
        });
        return;
      }

      setModel((current) => ({
        ...current,
        state: stateFromSnapshot(snapshot),
      }));
    },
    [],
  );

  const isCurrent = useCallback(
    (operation: number) =>
      mountedRef.current && operationRef.current === operation,
    [],
  );

  const startForOperation = useCallback(
    async (operation: number) => {
      if (!isCurrent(operation)) {
        return;
      }

      setModel((current) => ({
        ...current,
        state: { phase: "startingAgentServer" },
      }));
      startOperationRef.current = operation;

      try {
        const readyConnection = await controlPlane.start();
        if (isCurrent(operation)) {
          commitSnapshot({ phase: "ready", connection: readyConnection });
        }
      } catch (error) {
        if (isCurrent(operation)) {
          commitSnapshot({
            phase: "failed",
            error: safeControlPlaneError(error, "spawnFailed"),
          });
        }
      } finally {
        if (startOperationRef.current === operation) {
          startOperationRef.current = null;
        }
      }
    },
    [commitSnapshot, controlPlane, isCurrent],
  );

  const queryAndMaybeStart = useCallback(async () => {
    const operation = ++operationRef.current;

    try {
      const snapshot = await controlPlane.getStatus();
      if (!isCurrent(operation)) {
        return;
      }

      if (snapshot.phase === "stopped") {
        await startForOperation(operation);
        return;
      }

      commitSnapshot(snapshot);
    } catch (error) {
      if (isCurrent(operation)) {
        commitSnapshot({
          phase: "failed",
          error: safeControlPlaneError(error, "serverExited"),
        });
      }
    }
  }, [commitSnapshot, controlPlane, isCurrent, startForOperation]);

  const retry = useCallback((): Promise<void> => {
    const activeAttempt = recoveryAttemptRef.current;
    if (activeAttempt && !activeAttempt.settled) {
      return activeAttempt.promise;
    }

    const operation = ++operationRef.current;
    const attempt = createRecoveryAttempt(operation);
    recoveryAttemptRef.current = attempt;
    setModel((current) => ({ ...current, state: { phase: "booting" } }));

    const executeRecovery = async () => {
      try {
        const snapshot = await controlPlane.getStatus();
        if (!isCurrent(operation)) {
          return;
        }

        if (snapshot.phase === "ready") {
          commitSnapshot(snapshot);
          resolveRecovery(attempt);
          return;
        }

        if (snapshot.phase === "starting") {
          commitSnapshot(snapshot);
        } else if (snapshot.phase === "waitingForReadiness") {
          commitSnapshot(snapshot);
        } else {
          setModel((current) => ({
            ...current,
            state: { phase: "startingAgentServer" },
          }));
        }
        startOperationRef.current = operation;

        try {
          const readyConnection = await controlPlane.start();
          if (isCurrent(operation)) {
            commitSnapshot({ phase: "ready", connection: readyConnection });
            resolveRecovery(attempt);
          }
        } catch (error) {
          if (isCurrent(operation)) {
            const safeError = safeControlPlaneError(error, "spawnFailed");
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
          const safeError = safeControlPlaneError(error, "serverExited");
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
  }, [commitSnapshot, controlPlane, isCurrent]);

  useEffect(() => {
    let active = true;
    let unsubscribe: (() => void) | undefined;
    mountedRef.current = true;

    const onLifecycleSnapshot = (snapshot: AgentServerLifecycleSnapshot) => {
      if (!active) {
        return;
      }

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
        if (recoveryAttemptRef.current === recoveryAttempt) {
          recoveryAttemptRef.current = null;
        }
        return;
      }

      const belongsToCurrentStart =
        startOperationRef.current === operationRef.current;

      if (!isIntermediateStartEvent || !belongsToCurrentStart) {
        operationRef.current += 1;
      }
      commitSnapshot(snapshot);
    };

    const bootstrap = async () => {
      try {
        const nextUnsubscribe =
          await controlPlane.subscribe(onLifecycleSnapshot);
        if (!active) {
          nextUnsubscribe();
          return;
        }

        unsubscribe = nextUnsubscribe;
        await queryAndMaybeStart();
      } catch (error) {
        if (active) {
          const operation = ++operationRef.current;
          if (isCurrent(operation)) {
            commitSnapshot({
              phase: "failed",
              error: safeControlPlaneError(error, "serverExited"),
            });
          }
        }
      }
    };

    void bootstrap();

    return () => {
      active = false;
      mountedRef.current = false;
      operationRef.current += 1;
      const recoveryAttempt = recoveryAttemptRef.current;
      if (recoveryAttempt && !recoveryAttempt.settled) {
        rejectRecovery(recoveryAttempt, {
          category: "serverExited",
          message: "The Desktop bootstrap operation was cancelled.",
          retryable: true,
        });
        recoveryAttemptRef.current = null;
      }
      unsubscribe?.();
    };
  }, [commitSnapshot, controlPlane, isCurrent, queryAndMaybeStart]);

  const value = useMemo(
    () => ({
      state: model.state,
      lastReadyConnection: model.lastReadyConnection,
      retry,
    }),
    [model, retry],
  );

  return (
    <DesktopBootstrapContext value={value}>{children}</DesktopBootstrapContext>
  );
}
