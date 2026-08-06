import { useEffect, useMemo, useState } from "react";
import {
  useLangChainInterrupts,
  useLangChainInterruptState,
  useLangChainStream,
} from "@assistant-ui/react-langchain";

export type LangGraphInterrupt = {
  id?: string;
  value?: unknown;
  namespace?: readonly string[];
  checkpointId?: string;
};

export type ResolvedLangGraphInterruptState = {
  interrupts: readonly LangGraphInterrupt[];
  recoveryError?: string;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function stringArray(value: unknown): readonly string[] | undefined {
  return Array.isArray(value) && value.every((item) => typeof item === "string")
    ? value
    : undefined;
}

function checkpointIdFromState(state: Record<string, unknown>): string | undefined {
  const checkpoint = state.checkpoint;
  if (!isRecord(checkpoint)) return undefined;
  const checkpointId = checkpoint.checkpoint_id ?? checkpoint.checkpointId;
  return typeof checkpointId === "string" ? checkpointId : undefined;
}

function interruptsFromThreadState(state: unknown): LangGraphInterrupt[] {
  if (!isRecord(state) || !Array.isArray(state.tasks)) return [];

  const checkpointId = checkpointIdFromState(state);

  return state.tasks.flatMap((task) => {
    if (!isRecord(task) || !Array.isArray(task.interrupts)) return [];

    return task.interrupts.flatMap((interrupt) => {
      if (!isRecord(interrupt)) return [];
      return [
        {
          ...(typeof interrupt.id === "string" ? { id: interrupt.id } : {}),
          ...(Object.hasOwn(interrupt, "value")
            ? { value: interrupt.value }
            : {}),
          ...(stringArray(interrupt.ns ?? interrupt.namespace)
            ? { namespace: stringArray(interrupt.ns ?? interrupt.namespace) }
            : {}),
          ...(checkpointId ? { checkpointId } : {}),
        },
      ];
    });
  });
}

export function useResolvedLangGraphInterruptState(): ResolvedLangGraphInterruptState {
  const interrupt = useLangChainInterruptState() as
    | LangGraphInterrupt
    | undefined;
  const interrupts = useLangChainInterrupts() as
    | readonly LangGraphInterrupt[]
    | undefined;
  const stream = useLangChainStream();
  const [recoveredInterrupts, setRecoveredInterrupts] = useState<
    readonly LangGraphInterrupt[]
  >([]);
  const [recoveryError, setRecoveryError] = useState<string>();

  const localInterrupts = useMemo(() => {
    if (interrupts && interrupts.length > 0) return interrupts;
    return interrupt ? [interrupt] : [];
  }, [interrupt, interrupts]);
  const hasLocalInterrupts = localInterrupts.length > 0;
  const threadId = stream?.threadId;
  const isLoading = stream?.isLoading ?? false;
  const client = stream?.client;

  useEffect(() => {
    if (hasLocalInterrupts || !threadId || isLoading || !client) {
      setRecoveredInterrupts([]);
      setRecoveryError(undefined);
      return;
    }

    let cancelled = false;
    void client.threads
      .getState(threadId)
      .then((state) => {
        if (!cancelled) {
          setRecoveredInterrupts(interruptsFromThreadState(state));
          setRecoveryError(undefined);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setRecoveredInterrupts([]);
          setRecoveryError("无法恢复待审批状态。请刷新任务后重试。");
        }
      });

    return () => {
      cancelled = true;
    };
  }, [client, hasLocalInterrupts, isLoading, threadId]);

  return {
    interrupts: hasLocalInterrupts ? localInterrupts : recoveredInterrupts,
    ...(recoveryError ? { recoveryError } : {}),
  };
}

/** Backward-compatible narrow hook for consumers that only need interrupts. */
export function useResolvedLangGraphInterrupts(): readonly LangGraphInterrupt[] {
  return useResolvedLangGraphInterruptState().interrupts;
}
