"use client";
import { useCallback, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPluginClient } from "plugin-client";
import {
  newRequestId,
  type PluginClientError,
  type PluginClient,
} from "@/features/plugins/client";
import type {
  PluginOperationV3,
  PluginViewV3,
  PluginToggleReceiptV1,
  SetPluginConfigurationRequestV1,
} from "@/features/plugins/view-types";
export type PluginLifecycleState =
  | { readonly phase: "loading" }
  | { readonly phase: "ready"; readonly plugins: readonly PluginViewV3[] }
  | { readonly phase: "failed"; readonly error: PluginClientError };
export type PluginOperationMap = Readonly<
  Record<string, PluginOperationV3 | undefined>
>;
export type PluginQuickActionRunner = <T>(
  packageId: string,
  action: () => Promise<T>,
  project?: (result: T) => {
    kind: "pluginToggle" | "skillToggle";
    value: PluginToggleReceiptV1;
  },
) => Promise<T>;
const safeError = (caught: unknown): PluginClientError => ({
  category:
    caught &&
    typeof caught === "object" &&
    "category" in caught &&
    typeof caught.category === "string"
      ? caught.category
      : "hostUnavailable",
});
export function usePluginLifecycle(clientOverride?: PluginClient) {
  const client = useMemo(
    () => clientOverride ?? createPluginClient(),
    [clientOverride],
  );
  const [state, setState] = useState<PluginLifecycleState>({
    phase: "loading",
  });
  const [operations, setOperations] = useState<PluginOperationMap>({});
  const [quickActions, setQuickActions] = useState<
    Readonly<Record<string, boolean>>
  >({});
  const [marketplaceRefreshing, setMarketplaceRefreshing] = useState(false);
  const [marketplaceError, setMarketplaceError] = useState<PluginClientError>();
  const marketplaceRequest = useRef<{
    scope: { client: PluginClient; disposed: boolean };
    promise: Promise<void>;
  } | null>(null);
  const stateRef = useRef(state);
  const operationsRef = useRef(operations);
  const nextRead = useRef(0);
  const packageReads = useRef(new Map<string, number>());
  const latestListRead = useRef(0);
  const active = useRef<{ client: PluginClient; disposed: boolean } | null>(
    null,
  );
  const publish = useCallback((next: PluginLifecycleState) => {
    stateRef.current = next;
    setState(next);
  }, []);
  const mergeOperation = useCallback(
    (operation: PluginOperationV3): boolean => {
      const current = operationsRef.current[operation.packageId];
      if (
        current &&
        current.operationId !== operation.operationId &&
        current.startedAtMs > operation.startedAtMs
      )
        return false;
      if (
        current?.operationId === operation.operationId &&
        current.revision >= operation.revision
      )
        return false;
      const next = {
        ...operationsRef.current,
        [operation.packageId]: operation,
      };
      operationsRef.current = next;
      setOperations(next);
      return true;
    },
    [],
  );
  const registerOperation = useCallback(
    async (operation: PluginOperationV3): Promise<void> => {
      const scope = active.current;
      const read = ++nextRead.current;
      packageReads.current.set(operation.packageId, read);
      try {
        const view = await client.get(operation.packageId);
        const previous =
          stateRef.current.phase === "ready"
            ? stateRef.current.plugins.find(
                (p) => p.packageId === operation.packageId,
              )
            : undefined;
        if (
          packageReads.current.get(operation.packageId) !== read ||
          scope !== active.current ||
          scope?.disposed ||
          view.packageId !== operation.packageId ||
          view.operationId !== operation.operationId ||
          (previous &&
            previous.revision > view.revision &&
            previous.operationId !== operation.operationId)
        )
          return;
        const current = stateRef.current;
        if (current.phase === "ready") {
          publish({
            phase: "ready",
            plugins: current.plugins.map((plugin) =>
              plugin.packageId === view.packageId &&
              view.revision >= plugin.revision
                ? view
                : plugin,
            ),
          });
        }
        mergeOperation(operation);
      } catch {
        /* Keep the last confirmed operation when owner readback is unavailable. */
      }
    },
    [client, mergeOperation, publish],
  );
  const readProjection = useCallback(
    async (packageId?: string, marketplace = false) => {
      const scope = active.current;
      const read = ++nextRead.current;
      if (packageId !== undefined) packageReads.current.set(packageId, read);
      else {
        latestListRead.current = read;
        for (const id of packageReads.current.keys())
          packageReads.current.set(id, read);
      }
      const valid = () =>
        scope !== null &&
        active.current === scope &&
        scope.client === client &&
        !scope.disposed;
      const currentRead = () =>
        packageId === undefined
          ? latestListRead.current === read
          : packageReads.current.get(packageId) === read;
      try {
        const incoming =
          packageId === undefined
            ? await (marketplace ? client.refreshMarketplace() : client.list())
            : [await client.get(packageId)];
        if (!valid() || !currentRead()) return;
        if (packageId !== undefined && incoming[0]?.packageId !== packageId)
          throw { category: "contractViolation" };
        const previous =
          stateRef.current.phase === "ready" ? stateRef.current.plugins : [];
        const accepted = incoming.filter(
          (p) => (packageReads.current.get(p.packageId) ?? 0) <= read,
        );
        for (const plugin of accepted)
          packageReads.current.set(plugin.packageId, read);
        const merged =
          packageId === undefined
            ? [
                ...incoming.map(
                  (p) =>
                    previous.find(
                      (old) =>
                        old.packageId === p.packageId &&
                        (old.revision > p.revision || !accepted.includes(p)),
                    ) ?? p,
                ),
                ...previous.filter(
                  (p) =>
                    !incoming.some((next) => next.packageId === p.packageId) &&
                    (packageReads.current.get(p.packageId) ?? 0) > read,
                ),
              ]
            : [...previous];
        if (packageId !== undefined) {
          const updated = incoming[0];
          const index = merged.findIndex((p) => p.packageId === packageId);
          if (index < 0) merged.push(updated);
          else if (updated.revision >= merged[index].revision)
            merged[index] = updated;
        }
        publish({ phase: "ready", plugins: merged });
        const cleared = accepted.filter(
          (plugin) =>
            !plugin.operationId && operationsRef.current[plugin.packageId],
        );
        if (cleared.length) {
          const next = { ...operationsRef.current };
          for (const plugin of cleared) delete next[plugin.packageId];
          operationsRef.current = next;
          setOperations(next);
        }
        await Promise.all(
          accepted.map(async (plugin) => {
            if (!plugin.operationId) return;
            try {
              const operation = await client.getOperation(plugin.operationId);
              const latest =
                stateRef.current.phase === "ready"
                  ? stateRef.current.plugins.find(
                      (p) => p.packageId === plugin.packageId,
                    )
                  : undefined;
              if (
                valid() &&
                packageReads.current.get(plugin.packageId) === read &&
                latest?.operationId === plugin.operationId &&
                operation.operationId === plugin.operationId &&
                operation.packageId === plugin.packageId
              )
                mergeOperation(operation);
            } catch {
              /* The Host view remains the recovery fallback. */
            }
          }),
        );
      } catch (caught) {
        if (valid() && currentRead()) {
          if (marketplace) setMarketplaceError(safeError(caught));
          else if (stateRef.current.phase !== "ready")
            publish({ phase: "failed", error: safeError(caught) });
        }
      }
    },
    [client, publish, mergeOperation],
  );
  const refresh = useCallback(
    (packageId?: string) => readProjection(packageId),
    [readProjection],
  );
  const refreshMarketplace = useCallback(() => {
    const scope = active.current;
    if (!scope || scope.disposed || scope.client !== client)
      return Promise.resolve();
    if (marketplaceRequest.current?.scope === scope)
      return marketplaceRequest.current.promise;
    setMarketplaceRefreshing(true);
    setMarketplaceError(undefined);
    const promise = readProjection(undefined, true).finally(() => {
      if (active.current === scope && !scope.disposed) {
        marketplaceRequest.current = null;
        setMarketplaceRefreshing(false);
      }
    });
    marketplaceRequest.current = { scope, promise };
    return promise;
  }, [client, readProjection]);
  const configurationRequests = useRef(new Map<string, string>());
  const saveConfiguration = useCallback(
    async (request: SetPluginConfigurationRequestV1) => {
      const scope = active.current;
      configurationRequests.current.set(request.packageId, request.requestId);
      let unknownWrite: PluginClientError | undefined;
      try {
        await client.setConfiguration(request);
      } catch (caught) {
        const error = safeError(caught);
        if (!["hostUnavailable", "resultUnknown"].includes(error.category))
          throw error;
        unknownWrite = error;
      }
      let configuration;
      try {
        configuration = await client.getConfiguration(request.packageId);
      } catch (caught) {
        throw unknownWrite ?? safeError(caught);
      }
      if (scope !== active.current || scope?.disposed)
        throw { category: "connectionChanged" };
      if (
        configurationRequests.current.get(request.packageId) !==
        request.requestId
      )
        throw { category: "requestSuperseded" };
      if (configuration.packageId !== request.packageId)
        throw { category: "contractViolation" };
      if (!unknownWrite) await refresh(request.packageId);
      if (scope !== active.current || scope?.disposed)
        throw { category: "connectionChanged" };
      if (
        configurationRequests.current.get(request.packageId) !==
        request.requestId
      )
        throw { category: "requestSuperseded" };
      return {
        configuration,
        outcome: unknownWrite
          ? ("unconfirmed" as const)
          : ("confirmed" as const),
      };
    },
    [client, refresh],
  );
  const cancelOperation = useCallback(
    async (operationId: string) => {
      const scope = active.current;
      const operation = await client.cancelOperation(operationId);
      if (operation.operationId !== operationId)
        throw { category: "contractViolation" };
      if (scope === active.current && !scope?.disposed)
        registerOperation(operation);
      return operation;
    },
    [client, registerOperation],
  );
  const pending = useRef(new Map<string, number>());
  const canRetryUninstall = useCallback(
    (operationId: string) => {
      const scope = active.current;
      if (
        !scope ||
        scope.disposed ||
        scope.client !== client ||
        stateRef.current.phase !== "ready"
      )
        return false;
      return stateRef.current.plugins.some((plugin) => {
        const operation = operationsRef.current[plugin.packageId];
        return (
          plugin.operationId === operationId &&
          operation?.operationId === operationId &&
          operation.kind === "uninstall" &&
          operation.state === "failed" &&
          (operation.error === "pluginBusy" ||
            operation.error === "storageUnavailable")
        );
      });
    },
    [client],
  );
  const retryUninstall = useCallback(
    async (operationId: string) => {
      if (!canRetryUninstall(operationId) || stateRef.current.phase !== "ready")
        throw { category: "resultUnknown" };
      const plugin = stateRef.current.plugins.find(
        (view) => view.operationId === operationId,
      );
      if (!plugin) throw { category: "resultUnknown" };
      const scope = active.current;
      // Host resolves the saved original operation/journal. This is a new retry
      // intent with current CAS, never a reconstructed original uninstall request.
      const view = await client.retry({
        packageId: plugin.packageId,
        expectedRevision: plugin.revision,
        requestId: newRequestId(),
      });
      if (scope !== active.current || scope?.disposed)
        throw { category: "connectionChanged" };
      if (
        view.packageId !== plugin.packageId ||
        view.operationId !== operationId
      )
        throw { category: "contractViolation" };
      await refresh(plugin.packageId);
      return view;
    },
    [client, canRetryUninstall, refresh],
  );
  const runQuickAction = useCallback<PluginQuickActionRunner>(
    async (packageId, action, project) => {
      const scope = active.current;
      pending.current.set(packageId, (pending.current.get(packageId) ?? 0) + 1);
      setQuickActions((current) => ({ ...current, [packageId]: true }));
      let confirmed: ReturnType<NonNullable<typeof project>> | undefined;
      try {
        const result = await action();
        confirmed = project?.(result);
        return result;
      } finally {
        if (active.current === scope && !scope?.disposed) {
          if (confirmed?.value.packageId === packageId) {
            // The validated mutation response already confirms the setting.
            // Keep the normal reconciliation in the background.
            const kind = confirmed.kind;
            const value = confirmed.value;
            const current = stateRef.current;
            if (current.phase === "ready")
              publish({
                phase: "ready",
                plugins: current.plugins.map((plugin) =>
                  plugin.packageId === packageId &&
                  plugin.revision <= value.revision
                    ? {
                        ...plugin,
                        revision: value.revision,
                        ...(kind === "pluginToggle" && {
                          enabled: value.enabled,
                          mcpReady: value.enabled && plugin.mcpReady,
                          engineeringReady:
                            value.enabled && plugin.engineeringReady,
                        }),
                      }
                    : plugin,
                ),
              });
            void refresh(packageId);
          } else await refresh(packageId);
          if (active.current === scope && !scope?.disposed) {
            const count = Math.max(
              0,
              (pending.current.get(packageId) ?? 1) - 1,
            );
            pending.current.set(packageId, count);
            setQuickActions((current) => ({
              ...current,
              [packageId]: count > 0,
            }));
          }
        }
      }
    },
    [publish, refresh],
  );
  useLayoutEffect(() => {
    const scope = { client, disposed: false };
    active.current = scope;
    operationsRef.current = {};
    marketplaceRequest.current = null;
    queueMicrotask(() => {
      if (!scope.disposed) {
        setMarketplaceRefreshing(false);
        setMarketplaceError(undefined);
      }
    });
    queueMicrotask(() => {
      if (!scope.disposed) setOperations(operationsRef.current);
    });
    pending.current.clear();
    queueMicrotask(() => {
      if (!scope.disposed) setQuickActions({});
    });
    queueMicrotask(() => {
      if (!scope.disposed) publish({ phase: "loading" });
    });
    const disposers: (() => void)[] = [];
    const retain = (dispose: () => void) => {
      if (scope.disposed) dispose();
      else disposers.push(dispose);
    };
    void client
      .subscribe((hint) => {
        if (scope.disposed || active.current !== scope) return;
        void refresh(hint.packageId || undefined);
      })
      .then(retain)
      .catch(() => undefined);
    void client
      .subscribeOperations((operation) => {
        if (!scope.disposed && active.current === scope) {
          void registerOperation(operation);
        }
      })
      .then(retain)
      .catch(() => undefined);
    queueMicrotask(() => {
      if (!scope.disposed) {
        void refresh();
      }
    });
    return () => {
      scope.disposed = true;
      disposers.forEach((dispose) => dispose());
    };
  }, [client, publish, refresh, registerOperation]);
  return useMemo(
    () => ({
      client,
      state,
      operations,
      quickActions,
      marketplaceRefreshing,
      marketplaceError,
      refreshMarketplace,
      refresh,
      registerOperation,
      cancelOperation,
      runQuickAction,
      saveConfiguration,
      canRetryUninstall,
      retryUninstall,
    }),
    [
      client,
      state,
      operations,
      quickActions,
      marketplaceRefreshing,
      marketplaceError,
      refreshMarketplace,
      refresh,
      registerOperation,
      cancelOperation,
      runQuickAction,
      saveConfiguration,
      canRetryUninstall,
      retryUninstall,
    ],
  );
}
