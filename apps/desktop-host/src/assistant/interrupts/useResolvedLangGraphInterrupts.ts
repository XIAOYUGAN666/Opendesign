import { useEffect, useMemo, useState } from "react";
import {
  useLangChainInterrupts,
  useLangChainInterruptState,
  useLangChainStream,
} from "@assistant-ui/react-langchain";

export type LangGraphInterrupt = {
  id?: string;
  value?: unknown;
  namespace?: unknown;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function interruptsFromThreadState(state: unknown): LangGraphInterrupt[] {
  if (!isRecord(state) || !Array.isArray(state.tasks)) return [];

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
        },
      ];
    });
  });
}

export function useResolvedLangGraphInterrupts(): readonly LangGraphInterrupt[] {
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
      return;
    }

    let cancelled = false;
    void client.threads
      .getState(threadId)
      .then((state) => {
        if (!cancelled) {
          setRecoveredInterrupts(interruptsFromThreadState(state));
        }
      })
      .catch(() => {
        if (!cancelled) {
          setRecoveredInterrupts([]);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [client, hasLocalInterrupts, isLoading, threadId]);

  return hasLocalInterrupts ? localInterrupts : recoveredInterrupts;
}
