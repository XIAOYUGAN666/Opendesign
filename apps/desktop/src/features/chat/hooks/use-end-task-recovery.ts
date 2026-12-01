"use client";

import { useCallback, useEffect, useState } from "react";
import type { ApprovalTaskRuntime } from "@/features/chat/components/approval-presentation";
import type { EndTaskRecovery } from "@/features/chat/components/thread-loading-context";
import type { EndTaskState } from "@/features/plugins/agent-client";

export type EndTaskRecoveryOptions = {
  threadId: string;
  remoteId: string | undefined;
  taskRuntime: ApprovalTaskRuntime | undefined;
  revision: number;
  enabled: boolean;
};

export function useEndTaskRecovery({
  threadId,
  remoteId,
  taskRuntime,
  revision,
  enabled,
}: EndTaskRecoveryOptions): EndTaskRecovery {
  const [scope, setScope] = useState({
    threadId,
    remoteId,
    taskRuntime,
    revision,
    enabled,
    generation: 0,
  });
  if (
    scope.threadId !== threadId ||
    scope.remoteId !== remoteId ||
    scope.taskRuntime !== taskRuntime ||
    scope.revision !== revision ||
    scope.enabled !== enabled
  ) {
    setScope({
      threadId,
      remoteId,
      taskRuntime,
      revision,
      enabled,
      generation: scope.generation + 1,
    });
  }
  const [snapshot, setSnapshot] = useState<{
    threadId: string;
    remoteId: string;
    taskRuntime: ApprovalTaskRuntime;
    revision: number;
    generation: number;
    state: EndTaskState | "failed";
  } | null>(null);
  const available = enabled && Boolean(remoteId && taskRuntime?.readEndTask);
  useEffect(() => {
    if (!enabled || !remoteId || !taskRuntime?.readEndTask) return;
    const controller = new AbortController();
    let current = true;
    const identity = {
      threadId,
      remoteId,
      taskRuntime,
      revision,
      generation: scope.generation,
    };
    void Promise.resolve()
      .then(() => {
        if (controller.signal.aborted) return undefined;
        return taskRuntime.readEndTask!(remoteId, controller.signal);
      })
      .then(
        (state) => {
          if (!current || controller.signal.aborted || !state) return;
          setSnapshot({
            ...identity,
            state: state.threadId === remoteId ? state : "failed",
          });
        },
        () => {
          if (current && !controller.signal.aborted)
            setSnapshot({ ...identity, state: "failed" });
        },
      );
    return () => {
      current = false;
      controller.abort();
    };
  }, [threadId, remoteId, taskRuntime, revision, enabled, scope.generation]);
  const state = !available
    ? null
    : snapshot?.threadId === threadId &&
        snapshot.remoteId === remoteId &&
        snapshot.taskRuntime === taskRuntime &&
        snapshot.revision === revision &&
        snapshot.generation === scope.generation
      ? snapshot.state
      : "loading";
  const confirmEnded = useCallback(
    (requestId: string) => {
      setSnapshot((previous) => {
        if (
          !previous ||
          previous.threadId !== threadId ||
          previous.remoteId !== remoteId ||
          previous.taskRuntime !== taskRuntime ||
          previous.revision !== revision ||
          previous.generation !== scope.generation ||
          previous.state === "failed" ||
          previous.state.result?.requestId !== requestId ||
          previous.state.continuation?.requestId !== requestId
        )
          return previous;
        return {
          ...previous,
          state: {
            ...previous.state,
            result: { ...previous.state.result, status: "ended" },
            continuation: null,
          },
        };
      });
    },
    [threadId, remoteId, taskRuntime, revision, scope.generation],
  );
  return { state, confirmEnded };
}
