"use client";

import { useEffect, useState } from "react";

import { GenerationLoader } from "@/components/assistant-ui/elements/loading-state";

const TICK_INTERVAL_MS = 120;

export function AssistantLoadingState() {
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const intervalId = window.setInterval(() => {
      setTick((currentTick) => currentTick + 1);
    }, TICK_INTERVAL_MS);

    return () => window.clearInterval(intervalId);
  }, []);

  return (
    <GenerationLoader
      label="生成中"
      tick={tick}
      variant="rounded"
      role="status"
      aria-label="AI 正在生成"
      className="items-start"
    />
  );
}
