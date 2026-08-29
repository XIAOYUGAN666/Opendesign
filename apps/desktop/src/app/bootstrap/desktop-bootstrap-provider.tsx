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

const INITIAL_MODEL: BootstrapModel = { state: { phase: "booting" } };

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

  const retry = useCallback(async () => {
    const operation = ++operationRef.current;
    setModel((current) => ({ ...current, state: { phase: "booting" } }));

    try {
      const snapshot = await controlPlane.getStatus();
      if (!isCurrent(operation)) {
        return;
      }

      if (snapshot.phase === "ready") {
        commitSnapshot(snapshot);
        return;
      }

      await startForOperation(operation);
    } catch (error) {
      if (isCurrent(operation)) {
        commitSnapshot({
          phase: "failed",
          error: safeControlPlaneError(error, "serverExited"),
        });
      }
    }
  }, [commitSnapshot, controlPlane, isCurrent, startForOperation]);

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
