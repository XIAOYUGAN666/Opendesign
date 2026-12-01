"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useApiServerRuntime } from "@/lib/backend/lifecycle/api-server-provider";
import {
  KnowledgeClient,
  KnowledgeClientError,
} from "@/features/knowledge/knowledge-client";
import type {
  KnowledgeBaseSummary,
  KnowledgeDeletion,
} from "@/features/knowledge/knowledge-contract";

type CatalogClient = Pick<
  KnowledgeClient,
  | "listKnowledgeBases"
  | "createKnowledgeBase"
  | "patchKnowledgeBase"
  | "deleteKnowledgeBase"
> &
  Partial<
    Pick<KnowledgeClient, "getKnowledgeBaseOrder" | "reorderKnowledgeBases">
  >;
export type KnowledgeCatalogState = {
  readonly phase: "loading" | "ready" | "unavailable";
  readonly bases: readonly KnowledgeBaseSummary[];
  readonly byId: ReadonlyMap<string, KnowledgeBaseSummary>;
  readonly error: KnowledgeClientError | null;
  readonly orderRevision: string | null;
};
export type UseKnowledgeCatalogOptions = {
  readonly client?: CatalogClient;
  readonly enabled?: boolean;
};

function safeError(value: unknown) {
  return value instanceof KnowledgeClientError
    ? value
    : new KnowledgeClientError("apiUnavailable");
}

export function useKnowledgeCatalog(options: UseKnowledgeCatalogOptions = {}) {
  const api = useApiServerRuntime();
  const generatedClient = useMemo(
    () =>
      options.client || api.state.phase !== "ready"
        ? null
        : new KnowledgeClient(api.state.connection),
    [api.state, options.client],
  );
  const client = options.client ?? generatedClient;
  const enabled = options.enabled ?? true;
  const [state, setState] = useState<KnowledgeCatalogState>({
    phase: "loading",
    bases: [],
    byId: new Map(),
    error: null,
    orderRevision: null,
  });
  const generationRef = useRef(0);

  const reload = useCallback(async () => {
    const generation = ++generationRef.current;
    if (!enabled || !client) {
      setState({
        phase: "unavailable",
        bases: [],
        byId: new Map(),
        error: null,
        orderRevision: null,
      });
      return;
    }
    setState((current) => ({ ...current, phase: "loading", error: null }));
    try {
      const [received, order] = await Promise.all([
        client.listKnowledgeBases(),
        client.getKnowledgeBaseOrder?.(),
      ]);
      const byId = new Map(received.map((base) => [base.id, base]));
      if (
        order &&
        (order.baseIds.length !== byId.size ||
          order.baseIds.some((id) => !byId.has(id)))
      )
        throw new KnowledgeClientError("conflict", false);
      const bases = order ? order.baseIds.map((id) => byId.get(id)!) : received;
      if (generation !== generationRef.current) return;
      setState({
        phase: "ready",
        bases,
        byId: new Map(bases.map((base) => [base.id, base])),
        error: null,
        orderRevision: order?.orderRevision ?? null,
      });
    } catch (error) {
      if (generation !== generationRef.current) return;
      setState({
        phase: "unavailable",
        bases: [],
        byId: new Map(),
        error: safeError(error),
        orderRevision: null,
      });
    }
  }, [client, enabled]);

  useEffect(() => {
    // Expose the loading state while the server-authoritative catalog synchronizes.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload();
    return () => {
      generationRef.current += 1;
    };
  }, [reload]);

  const createBase = useCallback(
    async (request: Parameters<KnowledgeClient["createKnowledgeBase"]>[0]) => {
      if (!client) throw new KnowledgeClientError("apiUnavailable");
      const result = await client.createKnowledgeBase(request);
      await reload();
      return result;
    },
    [client, reload],
  );
  const patchBase = useCallback(
    async (
      id: string,
      request: Parameters<KnowledgeClient["patchKnowledgeBase"]>[1],
    ) => {
      if (!client) throw new KnowledgeClientError("apiUnavailable");
      const result = await client.patchKnowledgeBase(id, request);
      await reload();
      return result;
    },
    [client, reload],
  );
  const deleteBase = useCallback(
    async (id: string): Promise<KnowledgeDeletion> => {
      if (!client) throw new KnowledgeClientError("apiUnavailable");
      const result = await client.deleteKnowledgeBase(id);
      await reload();
      return result;
    },
    [client, reload],
  );
  const reorder = useCallback(
    async (baseIds: string[]) => {
      if (!client?.reorderKnowledgeBases || !state.orderRevision)
        throw new KnowledgeClientError("apiUnavailable");
      try {
        await client.reorderKnowledgeBases({
          baseIds,
          expectedOrderRevision: state.orderRevision,
        });
      } finally {
        await reload();
      }
    },
    [client, reload, state.orderRevision],
  );

  return useMemo(
    () => ({ ...state, reload, createBase, patchBase, deleteBase, reorder }),
    [createBase, deleteBase, patchBase, reload, state, reorder],
  );
}
