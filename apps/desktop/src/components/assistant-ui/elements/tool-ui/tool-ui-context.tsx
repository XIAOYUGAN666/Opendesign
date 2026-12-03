"use client";
import { createContext, useContext, type PropsWithChildren } from "react";
import {
  useAuiState,
  type ToolCallMessagePartProps,
} from "@assistant-ui/react";
import type { SourceActivityRecord } from "@/features/chat/generated/presentation-contract";
import {
  getSourceMessageIds,
  readToolDisplay,
} from "@/features/chat/run-activity-contract";
import { useThreadReadOnly } from "@/components/assistant-ui/elements/thread-readonly";

export type ToolUIScope = {
  liveRunning?: boolean;
  sources?: ReadonlyMap<string, SourceActivityRecord>;
  sourceId?: string;
  hideInlineApprovalActions?: boolean;
  externallyOwnedApprovalIds?: ReadonlySet<string>;
  approvalPreviews?: ReadonlyMap<string, string>;
};
const Context = createContext<ToolUIScope>({});
export function useToolUIContext() {
  return useContext(Context);
}
export function ToolUIContextProvider({
  children,
  ...scope
}: PropsWithChildren<ToolUIScope>) {
  return <Context.Provider value={scope}>{children}</Context.Provider>;
}
export function useToolUIScope(part: ToolCallMessagePartProps) {
  const scope = useToolUIContext();
  const liveRunning = useAuiState((s) => s.thread.isRunning);
  const readOnly = useThreadReadOnly();
  const ids = scope.sourceId ? [scope.sourceId] : getSourceMessageIds(part);
  const sources = ids.flatMap((id) =>
    scope.sources?.get(id) ? [scope.sources.get(id)!] : [],
  );
  const source = sources.length === 1 ? sources[0] : undefined;
  return {
    ...scope,
    liveRunning: scope.liveRunning ?? liveRunning,
    readOnly,
    source,
    descriptors: source?.toolDisplays,
    descriptor: source
      ? readToolDisplay(source, part.toolCallId, part.toolName)
      : undefined,
  };
}
