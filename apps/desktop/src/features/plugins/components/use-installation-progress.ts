"use client";

import { useEffect, useState } from "react";

import type {
  PluginOperationStageV2,
  PluginOperationV3,
} from "@/features/plugins/view-types";

const downloadEnd = 75;
const stageProgress: Record<PluginOperationStageV2, number> = {
  queued: 0,
  validating: 0,
  downloading: 0,
  verifying: downloadEnd,
  extracting: 80,
  publishing: 88,
  activating: 94,
  reconciling: 98,
  removing: 0,
  purging: 0,
  completed: 99,
};

function progressAt(operation: PluginOperationV3) {
  const total = operation.bytesTotal ?? 0;
  if (operation.stage === "downloading" && total > 0) {
    const fraction = (operation.bytesCompleted ?? 0) / total;
    return Math.floor(Math.max(0, Math.min(1, fraction)) * downloadEnd);
  }
  return stageProgress[operation.stage];
}

export function useInstallationProgress(
  operation?: PluginOperationV3 | null,
  submittedId?: string,
) {
  const [displayed, setDisplayed] = useState<{ id: string; percent: number }>();
  const [hiddenCompletion, setHiddenCompletion] = useState<string>();
  const installation =
    !operation?.discarded &&
    (operation?.kind === "install" || operation?.kind === "update")
      ? operation
      : undefined;
  const previous =
    displayed?.id === installation?.operationId ? displayed : undefined;
  const completedId =
    installation?.state === "succeeded" &&
    installation.operationId !== hiddenCompletion &&
    (previous || submittedId === installation.operationId)
      ? installation.operationId
      : undefined;
  let percent: number | null = null;
  if (installation && installation.state !== "succeeded") {
    percent = Math.max(previous?.percent ?? 0, progressAt(installation));
    if (previous?.percent !== percent) {
      setDisplayed({ id: installation.operationId, percent });
    }
  } else if (completedId) {
    percent = 100;
  } else if (displayed) {
    setDisplayed(undefined);
  }

  useEffect(() => {
    if (!completedId) return;
    const timer = window.setTimeout(() => {
      setHiddenCompletion(completedId);
      setDisplayed((current) =>
        current?.id === completedId ? undefined : current,
      );
    }, 1500);
    return () => window.clearTimeout(timer);
  }, [completedId]);
  return percent;
}
