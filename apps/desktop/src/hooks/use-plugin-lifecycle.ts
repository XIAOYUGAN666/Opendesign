"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  createPluginHostClient,
  type PluginClientError,
  type PluginHostClient,
  type PluginPackageId,
} from "@/lib/plugins/client";
import type { PluginViewV1 } from "@/lib/plugins/generated/host-contract";

export type PluginLifecycleState =
  | { readonly phase: "loading" }
  | { readonly phase: "ready"; readonly plugins: readonly PluginViewV1[] }
  | { readonly phase: "failed"; readonly error: PluginClientError };

function safeError(caught: unknown): PluginClientError {
  return typeof caught === "object" && caught !== null && "category" in caught
    ? (caught as PluginClientError)
    : { category: "hostUnavailable" };
}

export function usePluginLifecycle(clientOverride?: PluginHostClient) {
  const client = useMemo(
    () => clientOverride ?? createPluginHostClient(),
    [clientOverride],
  );
  const [state, setState] = useState<PluginLifecycleState>({
    phase: "loading",
  });
  const stateRef = useRef(state);

  const publish = useCallback((next: PluginLifecycleState) => {
    stateRef.current = next;
    setState(next);
  }, []);

  const refresh = useCallback(
    async (packageId?: PluginPackageId) => {
      try {
        const current = stateRef.current;
        const packageWasLoaded =
          packageId !== undefined &&
          current.phase === "ready" &&
          current.plugins.some((plugin) => plugin.packageId === packageId);

        if (!packageWasLoaded || packageId === undefined) {
          publish({ phase: "ready", plugins: await client.list() });
          return;
        }

        const updated = await client.get(packageId);
        if (updated.packageId !== packageId) {
          throw Object.freeze({ category: "contractViolation" });
        }
        const latest = stateRef.current;
        if (
          latest.phase !== "ready" ||
          !latest.plugins.some((plugin) => plugin.packageId === packageId)
        ) {
          publish({ phase: "ready", plugins: await client.list() });
          return;
        }
        const previous = latest.plugins.find(
          (plugin) => plugin.packageId === packageId,
        )!;
        if (updated.revision < previous.revision) return;
        publish({
          phase: "ready",
          plugins: latest.plugins.map((plugin) =>
            plugin.packageId === packageId ? updated : plugin,
          ),
        });
      } catch (caught) {
        publish({ phase: "failed", error: safeError(caught) });
      }
    },
    [client, publish],
  );

  useEffect(() => {
    let disposed = false;
    let unlisten: (() => void) | undefined;
    void Promise.resolve().then(() => {
      if (!disposed) return refresh();
      return undefined;
    });
    void client
      .subscribe((hint) => void refresh(hint.packageId))
      .then((dispose) => {
        if (disposed) dispose();
        else unlisten = dispose;
      })
      .catch(() => {
        // Listing/getting the Host snapshot remains the recovery truth.
      });
    return () => {
      disposed = true;
      unlisten?.();
    };
  }, [client, refresh]);

  return useMemo(() => ({ state, refresh }), [refresh, state]);
}
