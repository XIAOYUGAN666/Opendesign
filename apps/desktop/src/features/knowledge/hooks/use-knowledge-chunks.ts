"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useApiServerRuntime } from "@/lib/backend/lifecycle/api-server-provider";
import {
  KnowledgeClient,
  KnowledgeClientError,
} from "@/features/knowledge/knowledge-client";
import type {
  KnowledgeChunkPage,
  KnowledgeChunkQuery,
  KnowledgeChunkMutationCommand,
  KnowledgeOperationView,
} from "@/features/knowledge/knowledge-contract";

type ChunkClient = Pick<
  KnowledgeClient,
  "listKnowledgeChunks" | "mutateKnowledgeChunks" | "getKnowledgeOperation"
>;
function pause(signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const abort = () => {
      clearTimeout(timer);
      reject(new DOMException("Read cancelled", "AbortError"));
    };
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", abort);
      resolve();
    }, 750);
    if (signal.aborted) abort();
    else signal.addEventListener("abort", abort, { once: true });
  });
}

export function useKnowledgeChunks(
  baseId: string | null,
  documentId: string | null,
  query: KnowledgeChunkQuery,
  options: { client?: ChunkClient } = {},
) {
  const api = useApiServerRuntime();
  const connection = api.state.phase === "ready" ? api.state.connection : null;
  const generated = useMemo(
    () =>
      options.client || !connection ? null : new KnowledgeClient(connection),
    [connection, options.client],
  );
  const client = options.client ?? generated;
  const identity = useMemo(
    () => ({ client, baseId, documentId }),
    [client, baseId, documentId],
  );
  const active = useRef(identity);
  const [state, setState] = useState<{
    identity: typeof identity;
    phase: "idle" | "loading" | "ready" | "unavailable";
    page: KnowledgeChunkPage | null;
  }>({ identity, phase: "idle", page: null });
  const [pending, setPending] = useState(
    new Map<string, { identity: typeof identity; key: string }>(),
  );
  const [errors, setErrors] = useState(new Map<string, KnowledgeClientError>());
  const pendingRef = useRef(
    new Map<string, { identity: typeof identity; key: string }>(),
  );
  const controllers = useRef(new Set<AbortController>());
  const read = useRef<AbortController | null>(null);
  const generation = useRef(0);
  const serializedQuery = JSON.stringify(query);

  const reload = useCallback(async () => {
    const ticket = ++generation.current;
    read.current?.abort();
    if (!client || !baseId || !documentId) return;
    const controller = new AbortController();
    read.current = controller;
    setState((previous) => ({
      identity,
      phase: "loading",
      page: previous.identity === identity ? previous.page : null,
    }));
    try {
      const result = await client.listKnowledgeChunks(
        baseId,
        documentId,
        JSON.parse(serializedQuery),
        { signal: controller.signal },
      );
      if (result.knowledgeBaseId !== baseId || result.documentId !== documentId)
        throw new KnowledgeClientError("contractViolation", false);
      if (
        !controller.signal.aborted &&
        ticket === generation.current &&
        active.current === identity
      )
        setState({ identity, phase: "ready", page: result });
    } catch {
      if (
        !controller.signal.aborted &&
        ticket === generation.current &&
        active.current === identity
      )
        setState((previous) => ({
          identity,
          phase: "unavailable",
          page: previous.identity === identity ? previous.page : null,
        }));
    }
  }, [baseId, client, documentId, identity, serializedQuery]);

  useEffect(() => {
    active.current = identity;
    const current = controllers.current;
    return () => {
      read.current?.abort();
      for (const controller of current) controller.abort();
      current.clear();
    };
  }, [identity]);
  useEffect(() => {
    void reload();
    return () => {
      read.current?.abort();
    };
  }, [reload]);

  const mutate = useCallback(
    async (
      command: KnowledgeChunkMutationCommand,
    ): Promise<KnowledgeOperationView> => {
      if (!client || !baseId || !documentId)
        throw new KnowledgeClientError("apiUnavailable");
      const ids = command.create
        ? [command.create.chunkId]
        : command.patch
          ? [command.patch.chunkId]
          : (command.targets ?? []).map((target) => target.chunkId);
      if (ids.some((id) => pendingRef.current.get(id)?.identity === identity))
        throw new KnowledgeClientError("conflict", false);
      const key = crypto.randomUUID();
      const controller = new AbortController();
      controllers.current.add(controller);
      for (const id of ids) pendingRef.current.set(id, { identity, key });
      setPending(new Map(pendingRef.current));
      setErrors((previous) => {
        const next = new Map(previous);
        ids.forEach((id) => next.delete(id));
        return next;
      });
      try {
        let operation: KnowledgeOperationView;
        try {
          operation = await client.mutateKnowledgeChunks(
            baseId,
            documentId,
            command,
            key,
          );
        } catch (error) {
          if (!(error instanceof KnowledgeClientError) || !error.retryable)
            throw error;
          await pause(controller.signal);
          // An unknown admission result reuses its exact durable idempotency key.
          operation = await client.mutateKnowledgeChunks(
            baseId,
            documentId,
            command,
            key,
          );
        }
        while (operation.state === "queued" || operation.state === "running") {
          await pause(controller.signal);
          try {
            operation = await client.getKnowledgeOperation(
              operation.operationId,
              { signal: controller.signal },
            );
          } catch (error) {
            if (!(error instanceof KnowledgeClientError) || !error.retryable)
              throw error;
          }
        }
        if (active.current === identity) await reload();
        return operation;
      } catch (error) {
        if (active.current === identity && !controller.signal.aborted)
          setErrors((previous) => {
            const next = new Map(previous);
            for (const id of ids)
              next.set(
                id,
                error instanceof KnowledgeClientError
                  ? error
                  : new KnowledgeClientError("apiUnavailable"),
              );
            return next;
          });
        throw error;
      } finally {
        controllers.current.delete(controller);
        for (const id of ids)
          if (pendingRef.current.get(id)?.key === key)
            pendingRef.current.delete(id);
        if (active.current === identity && !controller.signal.aborted)
          setPending(new Map(pendingRef.current));
      }
    },
    [baseId, client, documentId, identity, reload],
  );

  return {
    phase: state.identity === identity ? state.phase : "loading",
    page: state.identity === identity ? state.page : null,
    pendingById: new Map(
      [...pending].filter(([, value]) => value.identity === identity),
    ),
    errorById: errors,
    reload,
    mutate,
  };
}
