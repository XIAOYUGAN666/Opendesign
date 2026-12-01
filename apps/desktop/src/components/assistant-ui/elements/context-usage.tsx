"use client";

import { useLangChainState, useLangChainStream } from "@assistant-ui/react-langchain";
import { useChannel } from "@langchain/react";
import { useContext } from "react";
import type { ContextUsageRecord } from "@/features/chat/generated/presentation-contract";
import { parseContextUsage } from "@/features/chat/context-usage-contract";
import { ContextDisplay } from "./context-display";
import { ComposerLayoutContext } from "./composer";
import { getUsagePercent } from "@/components/assistant-ui/utils/context-usage";
import { formatTokenCount } from "@/components/assistant-ui/utils/tokens";

const CUSTOM_CHANNEL = ["custom"] as const;
const tokenCountInK = new Intl.NumberFormat("zh-CN", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

function formatUsage(tokens: number): string {
  if (tokens > 0 && tokens < 100) return "<0.1K";
  return `~${tokenCountInK.format(tokens / 1_000)}K`;
}

function formatCapacity(tokens: number): string {
  if (tokens >= 1_000_000 && tokens < 1_100_000) return "1M";
  if (tokens >= 1_000_000) {
    return `${Math.round(tokens / 100_000) / 10}M`;
  }
  return formatTokenCount(tokens).toUpperCase();
}

export function ContextUsageRing({
  usage,
  iconOnly = false,
}: {
  usage: ContextUsageRecord;
  iconOnly?: boolean;
}) {
  const {
    contextWindow: capacity,
    compactionTriggerTokens: trigger,
    inputTokens,
    outputTokens,
    totalTokens,
  } = usage;
  if (!capacity || totalTokens == null) return null;

  const percent = getUsagePercent(totalTokens, capacity);
  return (
    <ContextDisplay.Ring
      modelContextWindow={capacity}
      usage={{ totalTokens }}
      resetKey={totalTokens === 0 ? `${usage.threadId}:zero` : usage.threadId}
      label={iconOnly ? `上下文用量：${Math.round(percent)}%` : "上下文用量"}
      showPercent={!iconOnly}
      className={iconOnly ? "size-8 justify-center p-0" : undefined}
      content={
        <div data-slot="context-usage-details" className="text-xs">
          <div className="flex items-baseline justify-between gap-3 tabular-nums">
            <span className="text-muted-foreground">
              上下文已用 <span className="text-foreground">{Math.round(percent)}%</span>
            </span>
            <span className="font-medium">{formatUsage(totalTokens)} / {formatCapacity(capacity)}</span>
          </div>
          <div data-slot="context-usage-track" className="bg-muted relative mt-2.5 flex h-1 overflow-hidden rounded-full">
            <span className="bg-[var(--ds-background-accent-blue-bolder)]" style={{ width: `${percent}%` }} />
            {trigger != null && (
              <span data-slot="context-usage-threshold" aria-label="自动压缩阈值"
                className="bg-foreground/75 absolute inset-y-0 w-px"
                style={{ left: `${getUsagePercent(trigger, capacity)}%` }} />
            )}
          </div>
          <dl className="mt-3 grid grid-cols-[1fr_auto] gap-x-3 gap-y-1.5 tabular-nums">
            {inputTokens != null && (
              <>
                <dt className="text-muted-foreground flex items-center gap-1.5">
                  <span aria-hidden="true" className="size-2 rounded-xs bg-[var(--ds-background-accent-blue-bolder)]" />输入
                </dt>
                <dd className="text-right">{formatUsage(inputTokens)}</dd>
              </>
            )}
            {outputTokens != null && (
              <>
                <dt className="text-muted-foreground flex items-center gap-1.5">
                  <span aria-hidden="true" className="size-2 rounded-xs bg-[var(--ds-background-accent-purple-bolder)]" />输出
                </dt>
                <dd className="text-right">{formatUsage(outputTokens)}</dd>
              </>
            )}
          </dl>
        </div>
      }
    />
  );
}

type Stream = NonNullable<ReturnType<typeof useLangChainStream>>;

function RuntimeContextUsage({ stream }: { stream: Stream }) {
  const { compact } = useContext(ComposerLayoutContext);
  const checkpoint = parseContextUsage(useLangChainState<unknown>("context_usage"));
  const events = useChannel(stream, CUSTOM_CHANNEL);
  const stored = checkpoint?.threadId === stream.threadId ? checkpoint : undefined;
  let latest = stored;
  if (stream.isLoading) {
    for (const item of events) {
      const raw = (item as { params?: { data?: unknown } }).params?.data;
      const event = ((raw as { payload?: unknown } | undefined)?.payload ?? raw) as
        { type?: string; name?: string; props?: unknown } | undefined;
      if (!event) continue;
      const data = parseContextUsage(event.props);
      if (event.type !== "ui" || event.name !== "context_usage" ||
          !data || data.threadId !== stream.threadId) continue;
      if (!latest || data.requestSequence > latest.requestSequence) {
        latest = data;
      }
    }
  }
  return latest ? <ContextUsageRing usage={latest} iconOnly={compact} /> : null;
}

export function ComposerContextUsage() {
  const stream = useLangChainStream();
  return stream ? <RuntimeContextUsage stream={stream} /> : null;
}
