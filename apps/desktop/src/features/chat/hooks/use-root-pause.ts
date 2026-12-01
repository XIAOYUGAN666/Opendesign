"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "@/components/ui/toast";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";
import {
  createRootPauseClient,
  type RootPauseStatus,
} from "@/features/plugins/agent-client";

type PauseClient = ReturnType<typeof createRootPauseClient>;

export function useRootPause(
  connection: AgentServerConnection | undefined,
  threadId: string | undefined,
  logicalTurnId: string | undefined,
  transportRunId: string | undefined,
) {
  const client = useMemo(
    () =>
      connection && threadId && logicalTurnId && transportRunId
        ? createRootPauseClient(connection, threadId, logicalTurnId)
        : undefined,
    [connection, logicalTurnId, threadId, transportRunId],
  );
  const [snapshot, setSnapshot] = useState<{
    client: PauseClient;
    status: RootPauseStatus;
  }>();
  const [requestClient, setRequestClient] = useState<PauseClient>();
  const request = useRef<AbortController | null>(null);
  const status = snapshot?.client === client ? snapshot?.status : undefined;
  const submitting = client != null && requestClient === client;

  useEffect(() => () => request.current?.abort(), [client]);

  useEffect(() => {
    if (!client || submitting || (status && status !== "pausing")) return;
    const abort = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const refresh = async () => {
      try {
        const signal = AbortSignal.any([
          abort.signal,
          AbortSignal.timeout(8_000),
        ]);
        const next = await client(signal);
        if (abort.signal.aborted) return;
        setSnapshot({ client, status: next });
        if (next === "pausing") timer = setTimeout(refresh, 300);
      } catch {
        if (!abort.signal.aborted) timer = setTimeout(refresh, 1500);
      }
    };
    void refresh();
    return () => {
      abort.abort();
      clearTimeout(timer);
    };
  }, [client, status, submitting]);

  const toggle = useCallback(() => {
    if (
      !client ||
      !transportRunId ||
      !status ||
      status === "pausing" ||
      request.current
    )
      return;
    const abort = new AbortController();
    request.current = abort;
    setRequestClient(() => client);
    const paused = status === "running";
    const signal = AbortSignal.any([abort.signal, AbortSignal.timeout(18_000)]);
    void client(signal, { transportRunId, paused })
      .then((next) => {
        if (!abort.signal.aborted) setSnapshot({ client, status: next });
      })
      .catch(() => {
        if (abort.signal.aborted) return;
        setSnapshot(undefined);
        toast.add({
          title: paused ? "暂停请求未确认" : "继续请求未确认",
          type: "error",
        });
      })
      .finally(() => {
        if (request.current !== abort) return;
        request.current = null;
        setRequestClient(undefined);
      });
  }, [client, status, transportRunId]);

  const onSupplementAccepted = useCallback(() => {
    setSnapshot((previous) =>
      previous && previous.client === client && previous.status === "paused"
        ? undefined
        : previous,
    );
  }, [client]);

  const control = useMemo(
    () =>
      client
        ? {
            pending: submitting || status === "pausing",
            disabled: !status || submitting || status === "pausing",
            paused: status === "paused",
            toggle,
          }
        : undefined,
    [client, status, submitting, toggle],
  );
  return { control, onSupplementAccepted };
}
