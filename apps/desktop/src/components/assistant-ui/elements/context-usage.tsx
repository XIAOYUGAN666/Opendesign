"use client";

import { useLangChainState, useLangChainStream } from "@assistant-ui/react-langchain";
import { useChannel } from "@langchain/react";
import type { ContextUsageRecord } from "@/lib/agent-server/generated/presentation-contract";
import { parseContextUsage } from "@/lib/agent-server/context-usage-contract";
import { ContextDisplay } from "./context-display";
import { formatTokenCount } from "../utils/tokens";

const CUSTOM_CHANNEL = ["custom"] as const;
const CATEGORIES = [
  ["system", "系统指令", "bg-muted-foreground/55"],
  ["messages", "对话消息", "bg-[var(--ds-link)]"],
  ["tools", "工具上下文", "bg-[var(--ds-background-accent-purple-bolder)]"],
  ["other", "其他开销", "bg-[var(--ds-background-accent-yellow-bolder)]"],
] as const;

function formatCapacity(tokens: number): string {
  if (tokens >= 1_000_000 && tokens < 1_100_000) return "1M";
  if (tokens >= 1_000_000) {
    return `${Math.round(tokens / 100_000) / 10}M`;
  }
  return formatTokenCount(tokens).toUpperCase();
}

export function ContextUsageRing({ usage }: { usage: ContextUsageRecord }) {
  const limit = usage.effectiveInputLimit;
  if (!limit) return null;
  const total = usage.reportedInputTokens ??
    CATEGORIES.reduce((sum, [key]) => sum + usage.estimated[key], 0);
  const percent = Math.round(total / limit * 1000) / 10;
  const estimate = usage.reportedInputTokens == null ? "~" : "";

  return (
    <ContextDisplay.Ring
      modelContextWindow={limit}
      usage={{ totalTokens: total }}
      resetKey={usage.threadId}
      label="上下文用量"
      content={
        <div data-slot="context-usage-details" className="text-xs">
          <div className="flex justify-between gap-3 tabular-nums">
            <span>上下文已用 {percent}%</span>
            <span>
              {estimate}{formatTokenCount(total).toUpperCase()}
              {usage.contextWindow ? ` / ${formatCapacity(usage.contextWindow)}` : null}
            </span>
          </div>
          <div data-slot="context-usage-track" className="bg-muted relative mt-2.5 flex h-1 overflow-hidden rounded-full">
            {CATEGORIES.map(([key, , color]) => (
              <span key={key} className={color + " shrink-0"}
                style={{ width: `${usage.estimated[key] / limit * 100}%` }} />
            ))}
            <span data-slot="context-usage-threshold" aria-label="自动压缩阈值"
              className="bg-foreground/75 absolute inset-y-0 w-px"
              style={{ left: `${usage.compactionThresholdPercent ?? 85}%` }} />
          </div>
          <div className="mt-3 grid gap-1.5">
            {CATEGORIES.map(([key, label, color]) => (
              <div key={key} className="flex items-center justify-between gap-3 tabular-nums">
                <span className="text-muted-foreground flex items-center gap-1.5">
                  <span className={color + " size-2 rounded-sm"} />{label}
                </span>
                <span>~{formatTokenCount(usage.estimated[key]).toUpperCase()}</span>
              </div>
            ))}
          </div>
        </div>
      }
    />
  );
}

type Stream = NonNullable<ReturnType<typeof useLangChainStream>>;

function RuntimeContextUsage({ stream }: { stream: Stream }) {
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
      if (!latest || data.requestSequence > latest.requestSequence ||
          (data.runId === latest.runId && data.requestSequence === latest.requestSequence &&
           latest.reportedInputTokens == null && data.reportedInputTokens != null)) {
        latest = data;
      }
    }
  }
  return latest ? <ContextUsageRing usage={latest} /> : null;
}

export function ComposerContextUsage() {
  const stream = useLangChainStream();
  return stream ? <RuntimeContextUsage stream={stream} /> : null;
}
