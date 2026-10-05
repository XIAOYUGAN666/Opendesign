"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { createPluginHostClient } from "plugin-host-client";
import type {
  PluginClientError,
  PluginHostClient,
  PluginPackageId,
} from "@/lib/plugins/client";
import type {
  PluginOperationV2,
  PluginViewV1,
} from "@/lib/plugins/generated/host-contract";

export type PluginLifecycleState =
  | { readonly phase: "loading" }
  | { readonly phase: "ready"; readonly plugins: readonly PluginViewV1[] }
  | { readonly phase: "failed"; readonly error: PluginClientError };

export type PluginOperationMap = Readonly<
  Record<PluginPackageId, PluginOperationV2 | undefined>
>;

export type PluginQuickActionRunner = <T>(
  packageId: PluginPackageId,
  action: () => Promise<T>,
) => Promise<T>;

function safeError(caught: unknown): PluginClientError {
  return typeof caught === "object" && caught !== null && "category" in caught
    ? (caught as PluginClientError)
    : { category: "hostUnavailable" };
}

const emptyOperations: PluginOperationMap = {
  "dlubal-rfem": undefined,
  rhino: undefined,
};

const emptyQuickActions: Readonly<Record<PluginPackageId, boolean>> = {
  "dlubal-rfem": false,
  rhino: false,
};

export function usePluginLifecycle(clientOverride?: PluginHostClient) {
  const client = useMemo(
    () => clientOverride ?? createPluginHostClient(),
    [clientOverride],
  );
  const [state, setState] = useState<PluginLifecycleState>({
    phase: "loading",
  });
  const [operations, setOperations] =
    useState<PluginOperationMap>(emptyOperations);
  const [quickActions, setQuickActions] = useState(emptyQuickActions);
  const stateRef = useRef(state);
  const operationsRef = useRef(operations);

  const publish = useCallback((next: PluginLifecycleState) => {
    stateRef.current = next;
    setState(next);
  }, []);

  const registerOperation = useCallback(
    (operation: PluginOperationV2): boolean => {
      const packageId = operation.packageId as PluginPackageId;
      const current = operationsRef.current[packageId];
      if (current) {
        if (current.operationId === operation.operationId) {
          if (current.revision >= operation.revision) return false;
        } else {
          const currentIsActive =
            current.state === "queued" || current.state === "running";
          const incomingIsActive =
            operation.state === "queued" || operation.state === "running";

          // Revisions are scoped to an operation ID and restart at 1 for every retry.
          // Since the Host permits one active operation per package, an incoming active
          // operation supersedes an older terminal result; a late terminal event from an
          // older operation must not replace the currently active one.
          if (currentIsActive !== incomingIsActive) {
            if (currentIsActive) return false;
          } else if (
            current.startedAtMs > operation.startedAtMs ||
            (current.startedAtMs === operation.startedAtMs &&
              current.updatedAtMs >= operation.updatedAtMs)
          ) {
            return false;
          }
        }
      }
      const next = { ...operationsRef.current, [packageId]: operation };
      operationsRef.current = next;
      setOperations(next);
      return true;
    },
    [],
  );

  const rehydrate = useCallback(
    async (plugins: readonly PluginViewV1[]) => {
      await Promise.all(
        plugins.map(async (plugin) => {
          if (!plugin.operationId) return;
          try {
            const operation = await client.getOperation(plugin.operationId);
            if (operation.operationId === plugin.operationId) {
              registerOperation(operation);
            }
          } catch {
            // The plugin snapshot remains the authoritative recovery fallback.
          }
        }),
      );
    },
    [client, registerOperation],
  );

  const refresh = useCallback(
    async (packageId?: PluginPackageId) => {
      try {
        const current = stateRef.current;
        if (packageId === undefined) {
          const plugins = await client.list();
          publish({ phase: "ready", plugins });
          await rehydrate(plugins);
          return;
        }

        const updated = await client.get(packageId);
        if (updated.packageId !== packageId) {
          throw Object.freeze({ category: "contractViolation" });
        }
        if (updated.operationId) {
          try {
            registerOperation(await client.getOperation(updated.operationId));
          } catch {
            // Keep the plugin snapshot usable if a terminal record was pruned.
          }
        }
        if (current.phase !== "ready") {
          const plugins = await client.list();
          publish({ phase: "ready", plugins });
          await rehydrate(plugins);
          return;
        }
        const previous = current.plugins.find(
          (plugin) => plugin.packageId === packageId,
        );
        if (!previous || updated.revision >= previous.revision) {
          publish({
            phase: "ready",
            plugins: current.plugins.some(
              (plugin) => plugin.packageId === packageId,
            )
              ? current.plugins.map((plugin) =>
                  plugin.packageId === packageId ? updated : plugin,
                )
              : [...current.plugins, updated],
          });
        }
      } catch (caught) {
        publish({ phase: "failed", error: safeError(caught) });
      }
    },
    [client, publish, rehydrate, registerOperation],
  );

  const cancelOperation = useCallback(
    async (operationId: string) => {
      const operation = await client.cancelOperation(operationId);
      registerOperation(operation);
      return operation;
    },
    [client, registerOperation],
  );

  const runQuickAction = useCallback<PluginQuickActionRunner>(
    async (packageId, action) => {
      setQuickActions((current) => ({ ...current, [packageId]: true }));
      try {
        return await action();
      } finally {
        setQuickActions((current) => ({ ...current, [packageId]: false }));
      }
    },
    [],
  );

  useEffect(() => {
    let disposed = false;
    let unlistenLifecycle: (() => void) | undefined;
    let unlistenOperations: (() => void) | undefined;
    void client
      .subscribe((hint) => {
        if (!disposed) void refresh(hint.packageId);
      })
      .then((dispose) => {
        if (disposed) dispose();
        else unlistenLifecycle = dispose;
      })
      .catch(() => undefined);
    void client
      .subscribeOperations((operation) => {
        if (!disposed && registerOperation(operation)) {
          if (
            operation.state === "succeeded" ||
            operation.state === "failed" ||
            operation.state === "cancelled"
          ) {
            void refresh(operation.packageId as PluginPackageId);
          }
        }
      })
      .then((dispose) => {
        if (disposed) dispose();
        else unlistenOperations = dispose;
      })
      .catch(() => undefined);
    queueMicrotask(() => {
      if (!disposed) void refresh();
    });
    return () => {
      disposed = true;
      unlistenLifecycle?.();
      unlistenOperations?.();
    };
  }, [client, refresh, registerOperation]);

  return useMemo(
    () => ({
      client,
      state,
      operations,
      quickActions,
      refresh,
      registerOperation,
      cancelOperation,
      runQuickAction,
    }),
    [
      cancelOperation,
      client,
      operations,
      quickActions,
      refresh,
      registerOperation,
      runQuickAction,
      state,
    ],
  );
}
