"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import {
  createApiServerLifecycleClient,
  parseApiServerClientError,
  type ApiServerClientError,
  type ApiServerConnection,
  type ApiServerLifecycleClient,
  type ApiServerLifecycleClientSnapshot,
} from "@/lib/api-server/api-server-lifecycle";

export type ApiServerLifecycleState =
  | { readonly phase: "selectingClient" }
  | { readonly phase: "booting" }
  | { readonly phase: "startingApiServer" }
  | { readonly phase: "waitingForReadiness" }
  | { readonly phase: "ready"; readonly connection: ApiServerConnection }
  | { readonly phase: "failed"; readonly error: ApiServerClientError };

export type UseApiServerLifecycleResult = {
  readonly state: ApiServerLifecycleState;
  readonly retry: () => Promise<void>;
};

export type UseApiServerLifecycleOptions = {
  readonly createClient?: () =>
    ApiServerLifecycleClient | Promise<ApiServerLifecycleClient>;
};

const INITIAL_STATE: ApiServerLifecycleState = { phase: "selectingClient" };
const STARTUP_RECONCILE_INTERVAL_MS = 250;

function waitForStartupReconcile(): Promise<void> {
  return new Promise((resolve) => {
    globalThis.setTimeout(resolve, STARTUP_RECONCILE_INTERVAL_MS);
  });
}

function safeLifecycleError(value: unknown): ApiServerClientError {
  try {
    return parseApiServerClientError(value);
  } catch {
    return { category: "contractViolation", retryable: true };
  }
}

function stateFromSnapshot(
  snapshot: Exclude<ApiServerLifecycleClientSnapshot, { phase: "stopped" }>,
): Exclude<ApiServerLifecycleState, { phase: "selectingClient" }> {
  switch (snapshot.phase) {
    case "starting":
      return { phase: "startingApiServer" };
    case "waitingForReadiness":
      return { phase: "waitingForReadiness" };
    case "ready":
      return { phase: "ready", connection: snapshot.connection };
    case "failed":
      return { phase: "failed", error: snapshot.error };
  }
}

const defaultClientFactory = () =>
  createApiServerLifecycleClient({
    e2eEnabled: process.env.NEXT_PUBLIC_E2E,
    e2eApiServerUrl: process.env.NEXT_PUBLIC_E2E_API_SERVER_URL,
    e2eApiPublicToken: process.env.NEXT_PUBLIC_E2E_API_PUBLIC_TOKEN,
    browserDevelopmentEnabled: process.env.NEXT_PUBLIC_BROWSER_DEV,
    browserApiServerUrl: process.env.NEXT_PUBLIC_BROWSER_API_SERVER_URL,
    browserApiPublicToken: process.env.NEXT_PUBLIC_BROWSER_API_PUBLIC_TOKEN,
    nodeEnvironment: process.env.NODE_ENV,
  });

export function useApiServerLifecycle(
  options: UseApiServerLifecycleOptions = {},
): UseApiServerLifecycleResult {
  const [state, setState] = useState<ApiServerLifecycleState>(INITIAL_STATE);
  const clientRef = useRef<ApiServerLifecycleClient | null>(null);
  const unsubscribeRef = useRef<(() => void) | null>(null);
  const mountedRef = useRef(false);
  const operationRef = useRef(0);
  const createClientRef = useRef<
    () => ApiServerLifecycleClient | Promise<ApiServerLifecycleClient>
  >(options.createClient ?? defaultClientFactory);

  const commitSnapshot = useCallback(
    (snapshot: ApiServerLifecycleClientSnapshot) => {
      if (snapshot.phase === "stopped") {
        setState({ phase: "booting" });
      } else {
        setState(stateFromSnapshot(snapshot));
      }
    },
    [],
  );

  const bootstrap = useCallback(async () => {
    const operation = ++operationRef.current;
    try {
      const client = await createClientRef.current();
      if (!mountedRef.current || operationRef.current !== operation) return;
      clientRef.current = client;
      let eventRevision = 0;
      let consumedEventRevision = 0;
      let latestEvent: ApiServerLifecycleClientSnapshot | null = null;
      const unsubscribe = await client.subscribe((snapshot) => {
        eventRevision += 1;
        latestEvent = snapshot;
        if (mountedRef.current) commitSnapshot(snapshot);
      });
      if (!mountedRef.current || operationRef.current !== operation) {
        unsubscribe();
        return;
      }
      unsubscribeRef.current?.();
      unsubscribeRef.current = unsubscribe;
      while (mountedRef.current && operationRef.current === operation) {
        const snapshot = await client.getStatus();
        if (!mountedRef.current || operationRef.current !== operation) return;
        if (eventRevision > consumedEventRevision) {
          consumedEventRevision = eventRevision;
          const latestPhase = (
            latestEvent as ApiServerLifecycleClientSnapshot | null
          )?.phase;
          if (latestPhase === "ready" || latestPhase === "failed") {
            return;
          }
        } else {
          commitSnapshot(snapshot);
          if (snapshot.phase === "ready" || snapshot.phase === "failed") {
            return;
          }
        }
        await waitForStartupReconcile();
      }
    } catch (error) {
      if (mountedRef.current && operationRef.current === operation) {
        setState({ phase: "failed", error: safeLifecycleError(error) });
      }
    }
  }, [commitSnapshot]);

  const retry = useCallback(async () => {
    const client = clientRef.current;
    if (!client) {
      await bootstrap();
      return;
    }
    const operation = ++operationRef.current;
    setState({ phase: "booting" });
    try {
      const snapshot = await client.getStatus();
      if (!mountedRef.current || operationRef.current !== operation) return;
      if (snapshot.phase !== "ready") commitSnapshot(snapshot);
      if (
        snapshot.phase === "starting" ||
        snapshot.phase === "waitingForReadiness"
      ) {
        return;
      }
      const connection = await client.retry();
      if (mountedRef.current && operationRef.current === operation) {
        setState({ phase: "ready", connection });
      }
    } catch (error) {
      if (mountedRef.current && operationRef.current === operation) {
        setState({ phase: "failed", error: safeLifecycleError(error) });
      }
      throw safeLifecycleError(error);
    }
  }, [bootstrap, commitSnapshot]);

  useEffect(() => {
    mountedRef.current = true;
    void bootstrap();
    return () => {
      mountedRef.current = false;
      operationRef.current += 1;
      unsubscribeRef.current?.();
      unsubscribeRef.current = null;
      clientRef.current = null;
    };
  }, [bootstrap]);

  return { state, retry };
}
