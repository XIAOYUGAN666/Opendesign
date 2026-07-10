import {
  createContext,
  useContext,
  useState,
  type PropsWithChildren,
} from "react";
import { useAuiEvent, useAuiState } from "@assistant-ui/react";

const LangGraphRunConfigsContext = createContext<
  ReadonlyMap<string, unknown> | undefined
>(undefined);

export function LangGraphRunConfigProvider({ children }: PropsWithChildren) {
  const threadId = useAuiState((state) => state.threads.mainThreadId);
  const runConfig = useAuiState((state) => state.composer.runConfig);
  const [runConfigs, setRunConfigs] = useState<ReadonlyMap<string, unknown>>(
    () => new Map(),
  );

  useAuiEvent("thread.runStart", () => {
    if (!threadId) return;

    setRunConfigs((current) => {
      if (current.get(threadId) === runConfig) return current;

      const next = new Map(current);
      next.set(threadId, runConfig);
      return next;
    });
  });

  return (
    <LangGraphRunConfigsContext.Provider value={runConfigs}>
      {children}
    </LangGraphRunConfigsContext.Provider>
  );
}

export function useLangGraphResumeRunConfig(fallback: unknown): unknown {
  const threadId = useAuiState((state) => state.threads.mainThreadId);
  const runConfigs = useContext(LangGraphRunConfigsContext);

  return (threadId && runConfigs?.get(threadId)) ?? fallback;
}
