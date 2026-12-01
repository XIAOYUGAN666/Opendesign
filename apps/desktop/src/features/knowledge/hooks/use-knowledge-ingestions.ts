"use client";

import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import { useApiServerRuntime } from "@/lib/backend/lifecycle/api-server-provider";
import {
  KnowledgeClient,
  KnowledgeClientError,
} from "@/features/knowledge/knowledge-client";
import type {
  KnowledgeIngestion,
  KnowledgeIngestionStage,
} from "@/features/knowledge/knowledge-contract";

const TERMINAL_STAGES = new Set<KnowledgeIngestionStage>([
  "published",
  "duplicate",
  "action_required",
  "retryable_failed",
  "terminal_failed",
  "canceled",
]);
type IngestionClient = Pick<
  KnowledgeClient,
  | "listKnowledgeIngestions"
  | "getKnowledgeIngestion"
  | "cancelKnowledgeIngestion"
  | "retryKnowledgeIngestion"
>;
export type UseKnowledgeIngestionsOptions = {
  readonly client?: IngestionClient;
  readonly knowledgeBaseId?: string | null;
  readonly ingestions: readonly KnowledgeIngestion[];
  readonly enabled?: boolean;
  readonly refreshCatalog?: () => void | Promise<void>;
  readonly refreshDetail?: () => void | Promise<void>;
};

function intervalForStage(stage: KnowledgeIngestionStage) {
  if (stage === "mineru_submitted" || stage === "mineru_processing")
    return 2_000;
  if (stage === "accepted" || stage === "staged" || stage === "source_prepared")
    return 750;
  return 1_000;
}

export function useKnowledgeIngestions(options: UseKnowledgeIngestionsOptions) {
  const { ingestions, knowledgeBaseId, refreshCatalog, refreshDetail } =
    options;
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
  const currentIdentity = useRef(identity);
  const enabled = options.enabled ?? true;
  const [jobs, setJobs] = useState<ReadonlyMap<string, KnowledgeIngestion>>(
    () => new Map(ingestions.map((job) => [job.id, job])),
  );
  const [visibilityRevision, setVisibilityRevision] = useState(0);
  const refreshedTerminalIds = useRef(new Set<string>());
  const pendingIds = useRef(new Set<string>());
  const [pendingById, setPendingById] = useState<ReadonlySet<string>>(
    new Set(),
  );
  useLayoutEffect(() => {
    currentIdentity.current = identity;
    pendingIds.current.clear();
    // Connection changes retire only this view's pending projection, not server tasks.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setPendingById(new Set());
  }, [identity]);

  useEffect(() => {
    // Intake responses are seeds only; subsequent state remains server-authoritative.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setJobs((current) => {
      const next = new Map(current);
      let changed = false;
      for (const job of ingestions) {
        const previous = current.get(job.id);
        if (
          previous?.updatedAt === job.updatedAt &&
          previous.stage === job.stage &&
          previous.progress === job.progress &&
          previous.attempt === job.attempt
        ) {
          continue;
        }
        next.set(job.id, job);
        changed = true;
      }
      return changed ? next : current;
    });
  }, [ingestions]);

  useEffect(() => {
    if (!enabled || !client || !knowledgeBaseId) {
      // A base switch must not retain another base's progress or actions.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setJobs(new Map());
      return;
    }
    const controller = new AbortController();
    setJobs(
      (current) =>
        new Map(
          [...current].filter(
            ([, job]) => job.knowledgeBaseId === knowledgeBaseId,
          ),
        ),
    );
    void client
      .listKnowledgeIngestions(knowledgeBaseId, {
        signal: controller.signal,
      })
      .then((recovered) => {
        if (controller.signal.aborted) return;
        setJobs((current) => {
          const next = new Map(
            [...current].filter(
              ([, job]) => job.knowledgeBaseId === knowledgeBaseId,
            ),
          );
          for (const job of recovered) next.set(job.id, job);
          return next;
        });
      })
      .catch(() => undefined);
    return () => controller.abort();
  }, [client, enabled, knowledgeBaseId]);

  useEffect(() => {
    const onVisibility = () => setVisibilityRevision((value) => value + 1);
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, []);

  useEffect(() => {
    for (const job of jobs.values()) {
      if (
        TERMINAL_STAGES.has(job.stage) &&
        !refreshedTerminalIds.current.has(job.id)
      ) {
        refreshedTerminalIds.current.add(job.id);
        void refreshCatalog?.();
        void refreshDetail?.();
      }
    }
    if (!enabled || !client || document.hidden) return;
    const active = [...jobs.values()].filter(
      (job) => !TERMINAL_STAGES.has(job.stage),
    );
    if (active.length === 0) return;
    const controller = new AbortController();
    const delay = Math.min(...active.map((job) => intervalForStage(job.stage)));
    const timer = globalThis.setTimeout(async () => {
      const settled = await Promise.allSettled(
        active.map((job) =>
          client.getKnowledgeIngestion(job.id, { signal: controller.signal }),
        ),
      );
      if (controller.signal.aborted) return;
      setJobs((current) => {
        const next = new Map(current);
        settled.forEach((result, index) => {
          if (result.status === "fulfilled") {
            const previous = next.get(active[index].id);
            if (
              !previous ||
              result.value.attempt > previous.attempt ||
              (result.value.attempt === previous.attempt &&
                Date.parse(result.value.updatedAt) >=
                  Date.parse(previous.updatedAt))
            )
              next.set(active[index].id, result.value);
          }
        });
        return next;
      });
    }, delay);
    return () => {
      globalThis.clearTimeout(timer);
      controller.abort();
    };
  }, [
    client,
    enabled,
    jobs,
    refreshCatalog,
    refreshDetail,
    visibilityRevision,
  ]);

  const upsert = useCallback((ingestions: readonly KnowledgeIngestion[]) => {
    setJobs((current) => {
      const next = new Map(current);
      for (const ingestion of ingestions) next.set(ingestion.id, ingestion);
      return next;
    });
  }, []);
  const cancel = useCallback(
    async (jobId: string) => {
      if (!client) throw new KnowledgeClientError("apiUnavailable");
      if (pendingIds.current.has(jobId))
        throw new KnowledgeClientError("conflict", false);
      pendingIds.current.add(jobId);
      setPendingById(new Set(pendingIds.current));
      try {
        const job = await client.cancelKnowledgeIngestion(jobId);
        if (currentIdentity.current === identity) upsert([job]);
        return job;
      } finally {
        if (currentIdentity.current === identity) {
          pendingIds.current.delete(jobId);
          setPendingById(new Set(pendingIds.current));
        }
      }
    },
    [client, upsert, identity],
  );
  const retry = useCallback(
    async (jobId: string) => {
      if (!client) throw new KnowledgeClientError("apiUnavailable");
      if (pendingIds.current.has(jobId))
        throw new KnowledgeClientError("conflict", false);
      pendingIds.current.add(jobId);
      setPendingById(new Set(pendingIds.current));
      try {
        const job = await client.retryKnowledgeIngestion(jobId);
        if (currentIdentity.current === identity) {
          refreshedTerminalIds.current.delete(jobId);
          upsert([job]);
        }
        return job;
      } finally {
        if (currentIdentity.current === identity) {
          pendingIds.current.delete(jobId);
          setPendingById(new Set(pendingIds.current));
        }
      }
    },
    [client, upsert, identity],
  );

  return useMemo(
    () => ({
      jobs: [...jobs.values()],
      byId: jobs,
      upsert,
      cancel,
      retry,
      pendingById,
    }),
    [cancel, jobs, retry, upsert, pendingById],
  );
}
