"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useApiServerRuntime } from "@/components/api-server-provider";
import {
  KnowledgeClient,
  KnowledgeClientError,
} from "@/lib/api-server/knowledge-client";
import type {
  KnowledgeIngestion,
  KnowledgeIngestionStage,
} from "@/lib/api-server/knowledge-contract";

const TERMINAL_STAGES = new Set<KnowledgeIngestionStage>([
  "published",
  "duplicate",
  "action_required",
  "retryable_failed",
  "terminal_failed",
]);
type IngestionClient = Pick<
  KnowledgeClient,
  | "listKnowledgeIngestions"
  | "getKnowledgeIngestion"
  | "confirmKnowledgeIngestion"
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
  const enabled = options.enabled ?? true;
  const [jobs, setJobs] = useState<ReadonlyMap<string, KnowledgeIngestion>>(
    () => new Map(ingestions.map((job) => [job.id, job])),
  );
  const [visibilityRevision, setVisibilityRevision] = useState(0);
  const refreshedTerminalIds = useRef(new Set<string>());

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
          if (result.status === "fulfilled")
            next.set(active[index].id, result.value);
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
  const confirm = useCallback(
    async (jobId: string) => {
      if (!client) throw new KnowledgeClientError("apiUnavailable");
      const job = await client.confirmKnowledgeIngestion(jobId);
      upsert([job]);
      return job;
    },
    [client, upsert],
  );
  const retry = useCallback(
    async (jobId: string) => {
      if (!client) throw new KnowledgeClientError("apiUnavailable");
      const job = await client.retryKnowledgeIngestion(jobId);
      refreshedTerminalIds.current.delete(jobId);
      upsert([job]);
      return job;
    },
    [client, upsert],
  );

  return useMemo(
    () => ({ jobs: [...jobs.values()], byId: jobs, upsert, confirm, retry }),
    [confirm, jobs, retry, upsert],
  );
}
