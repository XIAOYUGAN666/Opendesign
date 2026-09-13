"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useApiServerRuntime } from "@/components/api-server-provider";
import {
  KnowledgeClient,
  KnowledgeClientError,
} from "@/lib/api-server/knowledge-client";
import type {
  KnowledgeBaseSummary,
  KnowledgeDeletion,
} from "@/lib/api-server/knowledge-contract";

type CatalogClient = Pick<
  KnowledgeClient,
  | "listKnowledgeBases"
  | "createKnowledgeBase"
  | "patchKnowledgeBase"
  | "deleteKnowledgeBase"
>;
export type KnowledgeCatalogState = {
  readonly phase: "loading" | "ready" | "unavailable";
  readonly bases: readonly KnowledgeBaseSummary[];
  readonly byId: ReadonlyMap<string, KnowledgeBaseSummary>;
  readonly error: KnowledgeClientError | null;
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
      });
      return;
    }
    setState((current) => ({ ...current, phase: "loading", error: null }));
    try {
      const bases = await client.listKnowledgeBases();
      if (generation !== generationRef.current) return;
      setState({
        phase: "ready",
        bases,
        byId: new Map(bases.map((base) => [base.id, base])),
        error: null,
      });
    } catch (error) {
      if (generation !== generationRef.current) return;
      setState({
        phase: "unavailable",
        bases: [],
        byId: new Map(),
        error: safeError(error),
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

  return useMemo(
    () => ({ ...state, reload, createBase, patchBase, deleteBase }),
    [createBase, deleteBase, patchBase, reload, state],
  );
}
