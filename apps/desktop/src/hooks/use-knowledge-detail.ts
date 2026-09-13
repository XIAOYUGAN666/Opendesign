"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useApiServerRuntime } from "@/components/api-server-provider";
import {
  KnowledgeClient,
  KnowledgeClientError,
} from "@/lib/api-server/knowledge-client";
import type {
  KnowledgeBaseDetail,
  KnowledgeDocumentDetail,
} from "@/lib/api-server/knowledge-contract";

type DetailClient = Pick<
  KnowledgeClient,
  "getKnowledgeBase" | "getKnowledgeDocument" | "deleteKnowledgeDocument"
>;
export type UseKnowledgeDetailOptions = {
  readonly client?: DetailClient;
  readonly enabled?: boolean;
};

export function useKnowledgeDetail(
  knowledgeBaseId: string | null,
  options: UseKnowledgeDetailOptions = {},
) {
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
  const [state, setState] = useState<{
    phase: "idle" | "loading" | "ready" | "unavailable";
    base: KnowledgeBaseDetail | null;
    error: KnowledgeClientError | null;
  }>({ phase: "idle", base: null, error: null });
  const generationRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);

  const reload = useCallback(async () => {
    const generation = ++generationRef.current;
    abortRef.current?.abort();
    if (!enabled || !client || !knowledgeBaseId) {
      setState({ phase: "idle", base: null, error: null });
      return;
    }
    const controller = new AbortController();
    abortRef.current = controller;
    setState((current) => ({ ...current, phase: "loading", error: null }));
    try {
      const base = await client.getKnowledgeBase(knowledgeBaseId, {
        signal: controller.signal,
      });
      if (!controller.signal.aborted && generation === generationRef.current)
        setState({ phase: "ready", base, error: null });
    } catch (error) {
      if (controller.signal.aborted || generation !== generationRef.current)
        return;
      setState({
        phase: "unavailable",
        base: null,
        error:
          error instanceof KnowledgeClientError
            ? error
            : new KnowledgeClientError("apiUnavailable"),
      });
    }
  }, [client, enabled, knowledgeBaseId]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void reload();
    return () => {
      generationRef.current += 1;
      abortRef.current?.abort();
    };
  }, [reload]);

  const loadDocument = useCallback(
    async (documentId: string): Promise<KnowledgeDocumentDetail> => {
      if (!client || !knowledgeBaseId)
        throw new KnowledgeClientError("apiUnavailable");
      return client.getKnowledgeDocument(knowledgeBaseId, documentId);
    },
    [client, knowledgeBaseId],
  );
  const deleteDocument = useCallback(
    async (documentId: string) => {
      if (!client || !knowledgeBaseId)
        throw new KnowledgeClientError("apiUnavailable");
      const deletion = await client.deleteKnowledgeDocument(
        knowledgeBaseId,
        documentId,
      );
      await reload();
      return deletion;
    },
    [client, knowledgeBaseId, reload],
  );

  return useMemo(
    () => ({ ...state, reload, loadDocument, deleteDocument }),
    [deleteDocument, loadDocument, reload, state],
  );
}
