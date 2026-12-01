"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useApiServerRuntime } from "@/lib/backend/lifecycle/api-server-provider";
import {
  KnowledgeClient,
  KnowledgeClientError,
} from "@/features/knowledge/knowledge-client";
import type {
  KnowledgeBaseDetail,
  KnowledgeDocumentDetail,
  KnowledgeDocumentPatch,
  KnowledgeDocumentBatchCommand,
} from "@/features/knowledge/knowledge-contract";

type DetailClient = Pick<
  KnowledgeClient,
  "getKnowledgeBase" | "getKnowledgeDocument" | "deleteKnowledgeDocument"
> &
  Partial<
    Pick<
      KnowledgeClient,
      | "patchKnowledgeDocument"
      | "mutateKnowledgeDocuments"
      | "getKnowledgeOperation"
      | "getKnowledgeDocumentInfo"
    >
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
  const identity = useMemo(
    () => ({ client, knowledgeBaseId }),
    [client, knowledgeBaseId],
  );
  const activeIdentity = useRef(identity);
  useEffect(() => {
    activeIdentity.current = identity;
  }, [identity]);
  const enabled = options.enabled ?? true;
  type DetailState = {
    phase: "idle" | "loading" | "ready" | "unavailable";
    base: KnowledgeBaseDetail | null;
    error: KnowledgeClientError | null;
  };
  const [snapshot, setSnapshot] = useState<
    | (DetailState & {
        identity: typeof identity;
      })
    | null
  >(null);
  const state = useMemo<DetailState>(
    () =>
      enabled && snapshot?.identity === identity
        ? snapshot
        : { phase: "idle", base: null, error: null },
    [enabled, identity, snapshot],
  );
  const generationRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const pendingRef = useRef(
    new Map<string, { identity: typeof identity; key: string }>(),
  );
  const [pendingById, setPendingById] = useState<
    ReadonlyMap<string, { identity: typeof identity; key: string }>
  >(new Map());

  const reload = useCallback(async () => {
    const generation = ++generationRef.current;
    abortRef.current?.abort();
    if (!enabled || !client || !knowledgeBaseId) {
      setSnapshot(null);
      return;
    }
    const controller = new AbortController();
    abortRef.current = controller;
    setSnapshot((current) => ({
      identity,
      phase: "loading",
      base: current?.identity === identity ? current.base : null,
      error: null,
    }));
    try {
      const base = await client.getKnowledgeBase(knowledgeBaseId, {
        signal: controller.signal,
      });
      if (!controller.signal.aborted && generation === generationRef.current)
        setSnapshot({ identity, phase: "ready", base, error: null });
    } catch (error) {
      if (controller.signal.aborted || generation !== generationRef.current)
        return;
      const failure =
        error instanceof KnowledgeClientError
          ? error
          : new KnowledgeClientError("apiUnavailable");
      setSnapshot((current) => ({
        identity,
        phase: "unavailable",
        base:
          failure.retryable && current?.identity === identity
            ? current.base
            : null,
        error: failure,
      }));
    }
  }, [client, enabled, identity, knowledgeBaseId]);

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
  const removeAdmitted = useCallback(
    (ids: readonly string[]) => {
      const removed = new Set(ids);
      setSnapshot((current) => {
        if (current?.identity !== identity || !current.base) return current;
        const documents = current.base.documents.filter(
          (item) => !removed.has(item.id),
        );
        return {
          ...current,
          base: {
            ...current.base,
            documents,
            documentCount: documents.length,
          },
        };
      });
    },
    [identity],
  );
  const deleteDocument = useCallback(
    async (documentId: string) => {
      if (!client || !knowledgeBaseId)
        throw new KnowledgeClientError("apiUnavailable");
      const deletion = await client.deleteKnowledgeDocument(
        knowledgeBaseId,
        documentId,
      );
      if (activeIdentity.current === identity) {
        removeAdmitted([documentId]);
        await reload();
      }
      return deletion;
    },
    [client, knowledgeBaseId, reload, identity, removeAdmitted],
  );

  const patchDocument = useCallback(
    async (id: string, command: KnowledgeDocumentPatch) => {
      if (!client?.patchKnowledgeDocument || !knowledgeBaseId)
        throw new KnowledgeClientError("apiUnavailable");
      if (pendingRef.current.get(id)?.identity === identity)
        throw new KnowledgeClientError("conflict", false);
      const key = crypto.randomUUID();
      pendingRef.current.set(id, { identity, key });
      setPendingById(new Map(pendingRef.current));
      try {
        let result;
        try {
          result = await client.patchKnowledgeDocument(
            knowledgeBaseId,
            id,
            command,
            key,
          );
        } catch (error) {
          if (
            !(error instanceof KnowledgeClientError) ||
            !error.retryable ||
            activeIdentity.current !== identity
          )
            throw error;
          result = await client.patchKnowledgeDocument(
            knowledgeBaseId,
            id,
            command,
            key,
          );
        }
        if (activeIdentity.current === identity) await reload();
        return result;
      } finally {
        if (pendingRef.current.get(id)?.key === key)
          pendingRef.current.delete(id);
        if (activeIdentity.current === identity)
          setPendingById(new Map(pendingRef.current));
      }
    },
    [client, knowledgeBaseId, reload, identity],
  );
  const batchDocuments = useCallback(
    async (command: KnowledgeDocumentBatchCommand) => {
      if (
        !client?.mutateKnowledgeDocuments ||
        !client.getKnowledgeOperation ||
        !knowledgeBaseId
      )
        throw new KnowledgeClientError("apiUnavailable");
      const ids = command.targets.map((item) => item.documentId);
      if (ids.some((id) => pendingRef.current.get(id)?.identity === identity))
        throw new KnowledgeClientError("conflict", false);
      const key = crypto.randomUUID();
      ids.forEach((id) => pendingRef.current.set(id, { identity, key }));
      setPendingById(new Map(pendingRef.current));
      try {
        let result;
        try {
          result = await client.mutateKnowledgeDocuments(
            knowledgeBaseId,
            command,
            key,
          );
        } catch (error) {
          if (
            !(error instanceof KnowledgeClientError) ||
            !error.retryable ||
            activeIdentity.current !== identity
          )
            throw error;
          result = await client.mutateKnowledgeDocuments(
            knowledgeBaseId,
            command,
            key,
          );
        }
        while (result.state === "queued" || result.state === "running") {
          if (activeIdentity.current !== identity)
            throw new DOMException("Read cancelled", "AbortError");
          await new Promise((resolve) => setTimeout(resolve, 750));
          try {
            result = await client.getKnowledgeOperation(result.operationId);
          } catch (error) {
            if (!(error instanceof KnowledgeClientError) || !error.retryable)
              throw error;
          }
        }
        if (activeIdentity.current === identity) {
          if (command.action === "delete") {
            removeAdmitted(
              (result.items ?? [])
                .filter((item) => item.state === "applied")
                .map((item) => item.targetId),
            );
          }
          await reload();
        }
        return result;
      } finally {
        ids.forEach((id) => {
          if (pendingRef.current.get(id)?.key === key)
            pendingRef.current.delete(id);
        });
        if (activeIdentity.current === identity)
          setPendingById(new Map(pendingRef.current));
      }
    },
    [client, knowledgeBaseId, reload, identity, removeAdmitted],
  );
  const loadInfo = useCallback(
    async (id: string, signal?: AbortSignal) => {
      if (!client?.getKnowledgeDocumentInfo || !knowledgeBaseId)
        throw new KnowledgeClientError("apiUnavailable");
      return client.getKnowledgeDocumentInfo(knowledgeBaseId, id, { signal });
    },
    [client, knowledgeBaseId],
  );

  return useMemo(
    () => ({
      ...state,
      reload,
      loadDocument,
      deleteDocument,
      patchDocument,
      batchDocuments,
      loadInfo,
      pendingById: new Set(
        [...pendingById]
          .filter(([, entry]) => entry.identity === identity)
          .map(([id]) => id),
      ),
    }),
    [
      deleteDocument,
      loadDocument,
      reload,
      state,
      patchDocument,
      batchDocuments,
      loadInfo,
      pendingById,
      identity,
    ],
  );
}
