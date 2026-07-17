import {
  createContext,
  useContext,
  useState,
  type PropsWithChildren,
} from "react";
import { useAuiEvent, useAuiState } from "@assistant-ui/react";
import {
  agentRuntimeContextFromRunConfig,
  userTimeZoneFromOperatingSystem,
} from "@/assistant/modelCatalog";

const LangGraphRunConfigsContext = createContext<
  ReadonlyMap<string, unknown> | undefined
>(undefined);

function createRunConfigSnapshot(runConfig: unknown): Readonly<{ custom: object }> {
  const { user_time_zone: _previousTimeZone, ...context } =
    agentRuntimeContextFromRunConfig(runConfig);
  const userTimeZone = userTimeZoneFromOperatingSystem();
  const custom = Object.freeze({
    ...context,
    ...(userTimeZone ? { user_time_zone: userTimeZone } : {}),
  });

  return Object.freeze({ custom });
}

export function LangGraphRunConfigProvider({ children }: PropsWithChildren) {
  const threadId = useAuiState((state) => state.threads.mainThreadId);
  const runConfig = useAuiState((state) => state.composer.runConfig);
  const [runConfigs, setRunConfigs] = useState<ReadonlyMap<string, unknown>>(
    () => new Map(),
  );

  useAuiEvent("thread.runStart", () => {
    if (!threadId) return;

    setRunConfigs((current) => {
      const next = new Map(current);
      next.set(threadId, createRunConfigSnapshot(runConfig));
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
