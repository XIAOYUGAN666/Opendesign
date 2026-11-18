"use client";
import {
  createContext,
  useContext,
  useState,
  type PropsWithChildren,
  type ReactNode,
} from "react";
import { useAuiState, type MessagePrimitive } from "@assistant-ui/react";
import {
  ToolGroupRoot,
  ToolGroupTrigger,
  ToolGroupContent,
} from "@/components/assistant-ui/elements/tool-group.aui";
import type {
  MCPToolDisplay,
  SourceActivityRecord,
} from "@/lib/agent-server/generated/presentation-contract";
import { useToolUIContext } from "./tool-ui-context";
import { useThreadReadOnly } from "@/components/assistant-ui/elements/thread-readonly";
import {
  summarizeToolGroup,
  toolGroupKey,
  type PresentationPart,
} from "./tool-presentation";

const Choices = createContext<
  | {
      values: ReadonlyMap<string, boolean>;
      choose: (key: string, value: boolean) => void;
    }
  | undefined
>(undefined);
export function ToolGroupDisclosureProvider({ children }: PropsWithChildren) {
  const [values, setValues] = useState<ReadonlyMap<string, boolean>>(new Map());
  return (
    <Choices.Provider
      value={{
        values,
        choose: (key, value) =>
          setValues((old) => new Map(old).set(key, value)),
      }}
    >
      {children}
    </Choices.Provider>
  );
}
export function ToolActivityGroup({
  group,
  source,
  liveRunning,
  children,
}: {
  group: MessagePrimitive.GroupedParts.GroupPart;
  source?: SourceActivityRecord;
  liveRunning?: boolean;
  children: ReactNode;
}) {
  const message = useAuiState((s) => s.message);
  const runtimeLive = useAuiState((s) => s.thread.isRunning);
  const live = liveRunning ?? runtimeLive;
  const scope = useToolUIContext();
  const readOnly = useThreadReadOnly();
  const parts = group.indices.flatMap((index) =>
    message.parts[index]?.type === "tool-call"
      ? [
          !readOnly &&
          scope.externallyOwnedApprovalIds?.has(
            (message.parts[index] as PresentationPart).toolCallId ?? "",
          )
            ? ({
                ...message.parts[index],
                status: { type: "requires-action" },
              } as PresentationPart)
            : (message.parts[index] as PresentationPart),
        ]
      : [],
  );
  const first = parts[0]?.toolCallId;
  const key =
    source && first
      ? toolGroupKey({
          threadId: source.threadId,
          logicalRunId: source.logicalRunId,
          branchCheckpointId: source.branchCheckpointId ?? null,
          taskToolCallId: source.taskToolCallId ?? null,
          sourceMessageId: source.sourceMessageId,
          firstToolCallId: first,
        })
      : undefined;
  return (
    <ActivityToolGroup
      parts={parts}
      descriptors={source?.toolDisplays}
      live={live}
      sealed={!!source || !live}
      identity={key}
    >
      {children}
    </ActivityToolGroup>
  );
}

export function ActivityToolGroup({
  parts,
  descriptors,
  live,
  sealed,
  identity,
  children,
}: {
  parts: readonly PresentationPart[];
  descriptors?: readonly MCPToolDisplay[];
  live: boolean;
  sealed: boolean;
  identity?: string;
  children: ReactNode;
}) {
  const choices = useContext(Choices);
  const first = parts[0]?.toolCallId;
  const [local, setLocal] = useState<{
    value: boolean;
    key?: string;
    first?: string;
  }>();
  const summary = summarizeToolGroup(parts, { liveRunning: live, descriptors });
  const key = identity;
  const terminal = parts.every((part) =>
    ["complete", "incomplete"].includes(part.status?.type ?? ""),
  );
  const automatic =
    summary.waitingCount > 0 ||
    summary.failedCount > 0 ||
    (live && !(sealed && terminal));
  const manual = key
    ? (choices?.values.get(key) ??
      (local?.key === undefined && local?.first === first
        ? local?.value
        : undefined))
    : local?.value;
  return (
    <ToolGroupRoot
      variant="ghost"
      open={manual ?? automatic}
      onOpenChange={(value) => {
        setLocal({ value, key, first });
        if (key && choices) choices.choose(key, value);
      }}
    >
      <ToolGroupTrigger
        count={parts.length}
        icon={summary.Icon}
        label={
          parts.length
            ? (summary.title || "使用了工具") + " · " + parts.length + " 个工具"
            : "已思考"
        }
        active={summary.liveRunning}
        showActivitySpinner
        stateLabel={summary.stateLabel || undefined}
        stateError={summary.failedCount > 0}
      />
      <ToolGroupContent>
        <div className="ms-2 border-s border-border ps-4">{children}</div>
      </ToolGroupContent>
    </ToolGroupRoot>
  );
}
