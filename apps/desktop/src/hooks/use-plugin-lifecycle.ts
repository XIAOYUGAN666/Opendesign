"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

import {
  createPluginHostClient,
  type PluginClientError,
  type PluginHostClient,
} from "@/lib/plugins/client";
import type { PluginViewV1 } from "@/lib/plugins/generated/host-contract";

export type PluginLifecycleState =
  | { readonly phase: "loading" }
  | { readonly phase: "ready"; readonly plugins: readonly PluginViewV1[] }
  | { readonly phase: "failed"; readonly error: PluginClientError };

export function usePluginLifecycle(clientOverride?: PluginHostClient) {
  const client = useMemo(
    () => clientOverride ?? createPluginHostClient(),
    [clientOverride],
  );
  const [state, setState] = useState<PluginLifecycleState>({
    phase: "loading",
  });
  const refresh = useCallback(async () => {
    try {
      setState({ phase: "ready", plugins: await client.list() });
    } catch (caught) {
      setState({
        phase: "failed",
        error:
          typeof caught === "object" && caught !== null && "category" in caught
            ? (caught as PluginClientError)
            : { category: "hostUnavailable" },
      });
    }
  }, [client]);

  useEffect(() => {
    let disposed = false;
    let unlisten: (() => void) | undefined;
    void client
      .list()
      .then((plugins) => {
        if (!disposed) setState({ phase: "ready", plugins });
      })
      .catch((caught: unknown) => {
        if (disposed) return;
        setState({
          phase: "failed",
          error:
            typeof caught === "object" &&
            caught !== null &&
            "category" in caught
              ? (caught as PluginClientError)
              : { category: "hostUnavailable" },
        });
      });
    void client
      .subscribe(() => void refresh())
      .then((dispose) => {
        if (disposed) dispose();
        else unlisten = dispose;
      });
    return () => {
      disposed = true;
      unlisten?.();
    };
  }, [client, refresh]);

  return useMemo(() => ({ state, refresh }), [refresh, state]);
}
