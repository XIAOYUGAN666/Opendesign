import { useEffect, useId, useState, type ReactNode } from "react";
import type { ToolCallStatus } from "@langchain/react";
import type { LucideIcon } from "lucide-react";
import {
  AlertTriangle,
  BookOpen,
  Braces,
  CheckCircle2,
  ChevronDown,
  Clock3,
  Copy,
  Loader2,
  PlugZap,
  Search,
  Terminal,
  Wrench,
  XCircle,
} from "lucide-react";

import {
  errorMessage,
  formatToolValue,
  isWebSearchTool,
  normalizeToolOutput,
  parseMcpToolName,
  parseDlubalToolSummary,
  searchAnswer,
  searchResults,
  toolQuery,
  toolStatusClass,
  toolStatusLabel,
  truncateText,
  withoutVerboseFields,
  type ToolCallSnapshot,
} from "../lib/toolCalls";
import { isRecord, stringValue } from "../lib/values";
import type { MessageDerivedToolCall, ToolCallDisplayStatus, ToolCallView } from "../types";
import "./tool-timeline.css";

type StatusMeta = {
  ariaLabel: string;
  badgeClassName: string;
  cardClassName: string;
  icon: LucideIcon;
  iconClassName: string;
};

type ToolIconMeta = {
  icon: LucideIcon;
  label: string;
};

export type ToolSpecificCardProps<TInput, TOutput> = {
  snapshot: ToolCallSnapshot;
  input: TInput;
  output: TOutput | undefined;
};

type WebSearchToolOutput = {
  query?: string;
  results?: unknown[];
  answer?: string;
  summary?: string;
  content?: string;
};

type ToolCardRegistration = {
  matches: (name: string) => boolean;
  render: (snapshot: ToolCallSnapshot) => ReactNode | null;
};

function cx(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}

function isMessageDerivedToolCall(toolCall: ToolCallView): toolCall is MessageDerivedToolCall {
  return (toolCall as { source?: unknown }).source === "message";
}

function isPromiseLike<T>(value: unknown): value is Promise<T> {
  return Boolean(value) && typeof (value as { then?: unknown }).then === "function";
}

function initialToolCallSnapshot(toolCall: ToolCallView): ToolCallSnapshot {
  if (isMessageDerivedToolCall(toolCall)) {
    return {
      callId: toolCall.callId,
      name: toolCall.name,
      input: toolCall.input,
      output: toolCall.output,
      status: toolCall.status,
      error: toolCall.error,
      namespace: toolCall.namespace,
    };
  }

  const rawStatus = (toolCall as { status?: unknown }).status;
  const rawError = (toolCall as { error?: unknown }).error;
  const rawOutput = (toolCall as { output?: unknown }).output;
  const rawInput =
    (toolCall as { input?: unknown; args?: unknown }).input ??
    (toolCall as { args?: unknown }).args;

  return {
    callId: toolCall.callId,
    name: toolCall.name,
    input: rawInput,
    output: isPromiseLike(rawOutput) ? undefined : normalizeToolOutput(rawOutput),
    status: typeof rawStatus === "string" ? (rawStatus as ToolCallStatus) : "running",
    error: typeof rawError === "string" ? rawError : undefined,
    namespace: toolCall.namespace,
  };
}

function useToolCallSnapshot(toolCall: ToolCallView): ToolCallSnapshot {
  const [snapshot, setSnapshot] = useState(() => initialToolCallSnapshot(toolCall));

  useEffect(() => {
    let cancelled = false;
    setSnapshot(initialToolCallSnapshot(toolCall));

    if (isMessageDerivedToolCall(toolCall)) {
      return () => {
        cancelled = true;
      };
    }

    const rawToolCall = toolCall as {
      output?: unknown;
      status?: unknown;
      error?: unknown;
    };

    if (isPromiseLike<unknown>(rawToolCall.output)) {
      void rawToolCall.output
        .then((output) => {
          if (!cancelled) {
            setSnapshot((current) => ({
              ...current,
              output: normalizeToolOutput(output),
            }));
          }
        })
        .catch((error) => {
          if (!cancelled) {
            setSnapshot((current) => ({
              ...current,
              status: "error",
              error: errorMessage(error),
            }));
          }
        });
    }

    if (isPromiseLike<ToolCallStatus>(rawToolCall.status)) {
      void rawToolCall.status
        .then((status) => {
          if (!cancelled) {
            setSnapshot((current) => ({ ...current, status }));
          }
        })
        .catch((error) => {
          if (!cancelled) {
            setSnapshot((current) => ({
              ...current,
              status: "error",
              error: errorMessage(error),
            }));
          }
        });
    }

    if (isPromiseLike<string | undefined>(rawToolCall.error)) {
      void rawToolCall.error
        .then((error) => {
          if (!cancelled && error) {
            setSnapshot((current) => ({ ...current, status: "error", error }));
          }
        })
        .catch((error) => {
          if (!cancelled) {
            setSnapshot((current) => ({
              ...current,
              status: "error",
              error: errorMessage(error),
            }));
          }
        });
    }

    return () => {
      cancelled = true;
    };
  }, [toolCall]);

  return snapshot;
}

function statusMeta(status: ToolCallDisplayStatus): StatusMeta {
  if (status === "waiting") {
    return {
      ariaLabel: "等待工具结果",
      badgeClassName: "border-amber-200 bg-amber-50 text-amber-700",
      cardClassName: "border-amber-200/80 bg-amber-50/25",
      icon: Clock3,
      iconClassName: "text-amber-600",
    };
  }

  if (status === "finished") {
    return {
      ariaLabel: "工具执行成功",
      badgeClassName: "border-emerald-200 bg-emerald-50 text-emerald-700",
      cardClassName: "border-emerald-200/70 bg-emerald-50/25",
      icon: CheckCircle2,
      iconClassName: "text-emerald-600",
    };
  }

  if (status === "error") {
    return {
      ariaLabel: "工具执行失败",
      badgeClassName: "border-red-200 bg-red-50 text-red-700",
      cardClassName: "border-red-200/80 bg-red-50/30",
      icon: XCircle,
      iconClassName: "text-red-600",
    };
  }

  return {
    ariaLabel: "工具执行中",
    badgeClassName: "border-cyan-200 bg-cyan-50 text-cyan-700",
    cardClassName: "border-cyan-200/80 bg-cyan-50/30",
    icon: Loader2,
    iconClassName: "animate-spin text-cyan-600",
  };
}

function toolIconMeta(name: string): ToolIconMeta {
  if (name === "search_dlubal_knowledge") {
    return { icon: BookOpen, label: "知识检索工具" };
  }
  if (parseMcpToolName(name)) {
    return { icon: PlugZap, label: "MCP 工具" };
  }
  if (isWebSearchTool(name)) {
    return { icon: Search, label: "搜索工具" };
  }
  if (/shell|terminal|command|code|exec/i.test(name)) {
    return { icon: Terminal, label: "命令工具" };
  }
  return { icon: Wrench, label: "工具调用" };
}

function hasMeaningfulValue(value: unknown): boolean {
  if (value == null) {
    return false;
  }
  if (typeof value === "string") {
    return value.trim().length > 0;
  }
  if (Array.isArray(value)) {
    return value.length > 0;
  }
  if (typeof value === "object") {
    return Object.keys(value).length > 0;
  }
  return true;
}

function toolRecord(value: unknown): Record<string, unknown> {
  return isRecord(value) ? value : {};
}

function isProbablyMalformedJson(value: unknown): boolean {
  if (typeof value !== "string") {
    return false;
  }
  const trimmed = value.trim();
  if (!trimmed || !/^[{[]/.test(trimmed)) {
    return false;
  }
  try {
    JSON.parse(trimmed);
    return false;
  } catch {
    return true;
  }
}

function CodeBlock({ value, maxHeight = "max-h-48" }: { value: unknown; maxHeight?: string }) {
  return (
    <pre
      className={cx(
        "m-0 overflow-auto rounded-md border border-line/80 bg-slate-950 px-3 py-2",
        "font-mono text-[11px] leading-5 text-slate-100 shadow-inner",
        maxHeight,
      )}
    >
      {formatToolValue(withoutVerboseFields(value))}
    </pre>
  );
}

function toolArgEntries(input: unknown): Array<[string, string]> {
  if (!isRecord(input)) {
    if (typeof input === "string" && input.trim()) {
      return [["text", truncateText(input.trim(), 96)]];
    }
    if (hasMeaningfulValue(input)) {
      return [["value", truncateText(formatToolValue(input), 96)]];
    }
    return [];
  }

  return Object.entries(input)
    .filter(([, value]) => hasMeaningfulValue(value))
    .slice(0, 3)
    .map(([key, value]) => [
      key,
      truncateText(String(typeof value === "string" ? value : formatToolValue(value)), 96),
    ]);
}

function ToolArgsSummary({ input }: { input: unknown }) {
  const entries = toolArgEntries(input);

  return (
    <section className="tool-args-summary">
      <div className="tool-section-label">
        <Braces size={13} />
        <span>参数摘要</span>
      </div>
      {isProbablyMalformedJson(input) ? (
        <span className="tool-warning">
          <AlertTriangle size={12} />
          参数不是有效 JSON，已按文本展示。
        </span>
      ) : null}
      {entries.length > 0 ? (
        <dl>
          {entries.map(([key, value]) => (
            <div key={key}>
              <dt>{key}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      ) : (
        <p>此工具调用没有传入参数。</p>
      )}
    </section>
  );
}

function DlubalToolSummaryCard({ snapshot }: { snapshot: ToolCallSnapshot }) {
  const summary = parseDlubalToolSummary(snapshot);
  if (!summary) {
    return null;
  }

  return (
    <div
      className="grid gap-2 rounded-md border border-sky-200/80 bg-sky-50/60 p-3"
      data-testid="dlubal-tool-summary"
    >
      <div className="flex flex-wrap items-center gap-2">
        {summary.query ? (
          <span className="min-w-0 rounded-full border border-sky-200 bg-white/80 px-2 py-1 text-xs font-semibold text-sky-900">
            {summary.query}
          </span>
        ) : null}
        {summary.status ? (
          <span className="rounded-full border border-slate-200 bg-white/80 px-2 py-1 font-mono text-[11px] font-semibold text-slate-600">
            {summary.status}
          </span>
        ) : null}
      </div>
      {summary.citations.length > 0 ? (
        <ul className="m-0 grid gap-1 pl-4 text-xs text-slate-700">
          {summary.citations.map((citation) => (
            <li key={citation}>{citation}</li>
          ))}
        </ul>
      ) : null}
      {summary.error ? (
        <p className="m-0 rounded-md border border-red-200 bg-white/80 px-3 py-2 text-xs font-semibold text-red-700">
          {summary.error}
        </p>
      ) : snapshot.status === "waiting" ? (
        <p className="m-0 rounded-md border border-amber-200 bg-white/80 px-3 py-2 text-xs text-amber-700">
          已记录 Dlubal 工具调用，尚未收到工具结果。
        </p>
      ) : null}
    </div>
  );
}

function WebSearchSummary({
  snapshot,
}: ToolSpecificCardProps<Record<string, unknown>, WebSearchToolOutput>) {
  const query = toolQuery(snapshot.input, snapshot.output);
  const results = searchResults(snapshot.output);
  const answer = searchAnswer(snapshot.output);

  return (
    <div className="grid gap-2 rounded-md border border-line/70 bg-white/70 p-2.5 shadow-sm">
      {query ? (
        <div className="grid grid-cols-[52px_minmax(0,1fr)] gap-2 text-xs">
          <span className="font-bold text-slate-500">查询</span>
          <strong className="min-w-0 font-semibold text-slate-900">{query}</strong>
        </div>
      ) : null}
      {results.length > 0 ? (
        <ol className="m-0 grid list-none gap-2 p-0">
          {results.slice(0, 4).map((result, index) => (
            <li
              key={`${result.url ?? result.title ?? "result"}-${index}`}
              className="grid gap-1 rounded-md border border-line/70 bg-white px-3 py-2"
            >
              {result.title ? (
                <strong className="text-xs font-bold text-slate-900">{result.title}</strong>
              ) : null}
              {result.url ? (
                <span className="break-all font-mono text-[11px] text-cyan-700">{result.url}</span>
              ) : null}
              {result.content ? (
                <p className="m-0 text-xs leading-5 text-slate-600">
                  {truncateText(result.content)}
                </p>
              ) : null}
            </li>
          ))}
        </ol>
      ) : null}
      {results.length === 0 && answer ? (
        <p className="m-0 border-l-2 border-cyan-300 pl-3 text-xs leading-5 text-slate-700">
          {answer}
        </p>
      ) : null}
      {snapshot.status === "finished" && results.length === 0 && snapshot.output && !answer ? (
        <p className="m-0 rounded-md border border-dashed border-slate-200 bg-white px-3 py-2 text-xs text-slate-500">
          工具已返回结果，但没有可摘要的网页条目。
        </p>
      ) : null}
      {snapshot.status === "running" && results.length === 0 && !answer ? (
        <p className="m-0 rounded-md border border-dashed border-cyan-200 bg-cyan-50/70 px-3 py-2 text-xs text-cyan-700">
          正在执行 Web 搜索，等待结果返回。
        </p>
      ) : null}
      {snapshot.status === "waiting" && results.length === 0 && !answer ? (
        <p className="m-0 rounded-md border border-dashed border-amber-200 bg-amber-50/70 px-3 py-2 text-xs text-amber-700">
          已记录 Web 搜索调用，尚未收到工具结果。
        </p>
      ) : null}
    </div>
  );
}

function mcpResultSummary(value: unknown): string | undefined {
  if (typeof value === "string" && value.trim()) {
    return truncateText(value.trim());
  }
  if (!isRecord(value)) {
    return undefined;
  }
  for (const key of ["message", "summary", "content", "result", "status"]) {
    const text = stringValue(value[key]);
    if (text) {
      return truncateText(text);
    }
  }
  return undefined;
}

function McpToolSummary({
  snapshot,
}: ToolSpecificCardProps<Record<string, unknown>, Record<string, unknown>>) {
  const parts = parseMcpToolName(snapshot.name);
  if (!parts) {
    return null;
  }
  const result = snapshot.error ? String(snapshot.error) : mcpResultSummary(snapshot.output);

  return (
    <section
      className="grid gap-2 rounded-md border border-cyan-200/80 bg-cyan-50/60 p-3 text-xs shadow-sm"
      data-testid="mcp-tool-summary"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-bold text-cyan-700">MCP 工具</span>
        <span className="rounded-full border border-cyan-200 bg-white/80 px-2 py-1 font-semibold text-cyan-800">
          {parts.isControl ? "连接控制" : "已连接服务"}
        </span>
      </div>
      <div className="grid gap-2 md:grid-cols-2">
        <div className="grid gap-1">
          <span className="font-bold text-slate-500">服务器</span>
          <code className="rounded-md border border-cyan-200 bg-white/80 px-2 py-1 font-mono text-[12px] text-slate-900">
            {parts.server}
          </code>
        </div>
        <div className="grid gap-1">
          <span className="font-bold text-slate-500">工具</span>
          <code className="rounded-md border border-cyan-200 bg-white/80 px-2 py-1 font-mono text-[12px] text-slate-900">
            {parts.tool}
          </code>
        </div>
      </div>
      {snapshot.status === "running" ? (
        <p className="m-0 text-cyan-700">正在通过 MCP 执行工具。</p>
      ) : snapshot.status === "waiting" ? (
        <p className="m-0 text-amber-700">已记录 MCP 工具调用，尚未收到工具结果。</p>
      ) : null}
      {snapshot.status === "error" ? (
        <p className="m-0 rounded-md border border-red-200 bg-white/80 px-3 py-2 font-semibold text-red-700">
          {result ?? "MCP 工具执行失败"}
        </p>
      ) : result ? (
        <p className="m-0 rounded-md border border-cyan-200 bg-white/80 px-3 py-2 leading-5 text-slate-700">
          {result}
        </p>
      ) : snapshot.status === "finished" ? (
        <p className="m-0 rounded-md border border-dashed border-cyan-200 bg-white/80 px-3 py-2 text-slate-500">
          MCP 工具已返回结果，展开原始数据查看完整输出。
        </p>
      ) : null}
    </section>
  );
}

const toolCardRegistry: ToolCardRegistration[] = [
  {
    matches: (name) => name === "search_dlubal_knowledge",
    render: (snapshot) => <DlubalToolSummaryCard snapshot={snapshot} />,
  },
  {
    matches: (name) => parseMcpToolName(name) !== null,
    render: (snapshot) => (
      <McpToolSummary
        snapshot={snapshot}
        input={toolRecord(snapshot.input)}
        output={toolRecord(snapshot.output)}
      />
    ),
  },
  {
    matches: isWebSearchTool,
    render: (snapshot) => (
      <WebSearchSummary
        snapshot={snapshot}
        input={toolRecord(snapshot.input)}
        output={toolRecord(snapshot.output) as WebSearchToolOutput}
      />
    ),
  },
];

function renderSpecificToolCard(snapshot: ToolCallSnapshot): ReactNode | null {
  const registration = toolCardRegistry.find((entry) => entry.matches(snapshot.name));
  return registration?.render(snapshot) ?? null;
}

function ToolResultSummary({ snapshot }: { snapshot: ToolCallSnapshot }) {
  const hasResult = hasMeaningfulValue(snapshot.output) || Boolean(snapshot.error);
  const specificCard = renderSpecificToolCard(snapshot);

  if (specificCard) {
    return <>{specificCard}</>;
  }

  if (snapshot.status === "running" && !hasResult) {
    return (
      <p className="m-0 rounded-md border border-dashed border-cyan-200 bg-cyan-50/70 px-3 py-2 text-xs text-cyan-700">
        工具正在执行，等待结果返回。
      </p>
    );
  }

  if (snapshot.status === "waiting" && !hasResult) {
    return (
      <p className="m-0 rounded-md border border-dashed border-amber-200 bg-amber-50/70 px-3 py-2 text-xs text-amber-700">
        已记录工具调用，尚未收到工具结果。
      </p>
    );
  }

  if (snapshot.status === "error" || hasResult) {
    return (
      <section className="tool-fallback-summary" data-testid="tool-fallback-summary">
        <span className="tool-section-label">
          <Wrench size={13} />
          <span>通用工具</span>
        </span>
        <p>使用了未配置专属界面的工具。</p>
        {snapshot.status === "error" ? (
          <p className="tool-error-text">
            {String(snapshot.error ?? snapshot.output ?? "工具调用失败")}
          </p>
        ) : null}
      </section>
    );
  }

  return (
    <p className="m-0 rounded-md border border-dashed border-slate-200 bg-white px-3 py-2 text-xs text-slate-500">
      工具已完成，未返回可展示结果。
    </p>
  );
}

function ToolCallRawData({ snapshot }: { snapshot: ToolCallSnapshot }) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState<"input" | "output" | null>(null);
  const panelId = useId();
  const hasOutput = hasMeaningfulValue(snapshot.output) || Boolean(snapshot.error);
  const outputValue = snapshot.error ?? snapshot.output;

  function copyRawValue(value: unknown, type: "input" | "output"): void {
    const text = formatToolValue(withoutVerboseFields(value));
    void navigator.clipboard?.writeText(text);
    setCopied(type);
  }

  return (
    <div className="mt-3 rounded-md border border-line/70 bg-white/60 p-2 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-[11px] font-bold uppercase text-slate-500">原始数据</span>
        <button
          type="button"
          className={cx(
            "inline-flex min-h-8 cursor-pointer items-center gap-1.5 rounded-md border border-line",
            "bg-white px-2.5 text-xs font-bold text-slate-700 shadow-sm transition-all duration-200",
            "hover:border-cyan-300 hover:bg-cyan-50 hover:text-cyan-800",
          )}
          aria-expanded={open}
          aria-controls={panelId}
          onClick={() => setOpen((current) => !current)}
        >
          <ChevronDown
            size={14}
            className={cx("transition-transform duration-200", open && "rotate-180")}
            aria-hidden="true"
          />
          {open ? "隐藏原始数据" : "查看原始数据"}
        </button>
      </div>
      {open ? (
        <div id={panelId} className="mt-2 grid gap-2 md:grid-cols-2">
          <section className="min-w-0 rounded-md border border-line/70 bg-slate-50/80 p-2.5">
            <header className="mb-2 flex items-center justify-between gap-2">
              <span className="text-[11px] font-bold uppercase text-slate-500">输入</span>
              <button
                type="button"
                className="inline-flex min-h-7 cursor-pointer items-center gap-1.5 rounded-md border border-line bg-white px-2 text-[11px] font-bold text-slate-600 transition-all duration-200 hover:border-cyan-300 hover:bg-cyan-50 hover:text-cyan-800"
                onClick={() => copyRawValue(snapshot.input, "input")}
              >
                <Copy size={12} aria-hidden="true" />
                {copied === "input" ? "已复制输入" : "复制输入"}
              </button>
            </header>
            <CodeBlock value={snapshot.input ?? {}} maxHeight="max-h-56" />
          </section>
          <section className="min-w-0 rounded-md border border-line/70 bg-slate-50/80 p-2.5">
            <header className="mb-2 flex items-center justify-between gap-2">
              <span className="text-[11px] font-bold uppercase text-slate-500">
                {snapshot.status === "error" ? "错误" : "输出"}
              </span>
              <button
                type="button"
                className="inline-flex min-h-7 cursor-pointer items-center gap-1.5 rounded-md border border-line bg-white px-2 text-[11px] font-bold text-slate-600 transition-all duration-200 hover:border-cyan-300 hover:bg-cyan-50 hover:text-cyan-800 disabled:cursor-not-allowed disabled:opacity-50"
                disabled={!hasOutput}
                onClick={() => copyRawValue(outputValue, "output")}
              >
                <Copy size={12} aria-hidden="true" />
                {copied === "output" ? "已复制输出" : "复制输出"}
              </button>
            </header>
            {hasOutput ? (
              <CodeBlock value={outputValue} maxHeight="max-h-56" />
            ) : snapshot.status === "running" ? (
              <p className="m-0 rounded-md border border-dashed border-cyan-200 bg-white px-3 py-2 text-xs text-cyan-700">
                等待工具输出
              </p>
            ) : snapshot.status === "waiting" ? (
              <p className="m-0 rounded-md border border-dashed border-amber-200 bg-white px-3 py-2 text-xs text-amber-700">
                尚未收到工具输出。
              </p>
            ) : (
              <p className="m-0 rounded-md border border-dashed border-slate-200 bg-white px-3 py-2 text-xs text-slate-500">
                工具未返回可复制的输出。
              </p>
            )}
          </section>
        </div>
      ) : null}
    </div>
  );
}

function useToolStatusCounts(toolCalls: ToolCallView[]): Record<ToolCallDisplayStatus, number> {
  const [statuses, setStatuses] = useState<Record<string, ToolCallDisplayStatus>>({});

  useEffect(() => {
    let cancelled = false;
    const initialStatuses = Object.fromEntries(
      toolCalls.map((toolCall) => [toolCall.callId, initialToolCallSnapshot(toolCall).status]),
    );
    setStatuses(initialStatuses);

    toolCalls.forEach((toolCall) => {
      if (isMessageDerivedToolCall(toolCall)) {
        return;
      }

      const rawStatus = (toolCall as { status?: unknown }).status;
      const rawError = (toolCall as { error?: unknown }).error;

      if (isPromiseLike<ToolCallStatus>(rawStatus)) {
        void rawStatus
          .then((status) => {
            if (!cancelled) {
              setStatuses((current) => ({ ...current, [toolCall.callId]: status }));
            }
          })
          .catch(() => {
            if (!cancelled) {
              setStatuses((current) => ({ ...current, [toolCall.callId]: "error" }));
            }
          });
      }

      if (isPromiseLike<string | undefined>(rawError)) {
        void rawError.then((error) => {
          if (!cancelled && error) {
            setStatuses((current) => ({ ...current, [toolCall.callId]: "error" }));
          }
        });
      }
    });

    return () => {
      cancelled = true;
    };
  }, [toolCalls]);

  return toolCalls.reduce<Record<ToolCallDisplayStatus, number>>(
    (counts, toolCall) => {
      const status = statuses[toolCall.callId] ?? initialToolCallSnapshot(toolCall).status;
      counts[status] += 1;
      return counts;
    },
    { running: 0, waiting: 0, finished: 0, error: 0 },
  );
}

export function ToolCallCard({ toolCall }: { toolCall: ToolCallView }) {
  const snapshot = useToolCallSnapshot(toolCall);
  const status = statusMeta(snapshot.status);
  const StatusIcon = status.icon;
  const toolIcon = toolIconMeta(snapshot.name);
  const ToolIcon = toolIcon.icon;
  const statusClass = toolStatusClass(snapshot.status);

  return (
    <li
      className={cx(
        "run-timeline-item group overflow-hidden rounded-lg border bg-surface/90 shadow-sm",
        "backdrop-blur transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md",
        "motion-reduce:transition-none motion-reduce:hover:translate-y-0",
        status.cardClassName,
      )}
      data-testid="run-timeline-item"
      data-status={statusClass}
    >
      <article className="grid gap-3 p-3">
        <header className="grid grid-cols-[34px_minmax(0,1fr)] gap-3">
          <div
            className="flex h-8 w-8 items-center justify-center rounded-md border border-line/70 bg-white/80 text-cyan-700 shadow-sm"
            title={toolIcon.label}
            aria-hidden="true"
          >
            <ToolIcon size={16} />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <strong className="min-w-0 break-all font-mono text-[13px] font-bold text-slate-950">
                {snapshot.name}
              </strong>
              <span
                className={cx(
                  "inline-flex items-center gap-1.5 rounded-full border px-2 py-1 text-[11px] font-bold",
                  status.badgeClassName,
                )}
                aria-label={status.ariaLabel}
                aria-live="polite"
              >
                <StatusIcon size={13} className={status.iconClassName} aria-hidden="true" />
                {toolStatusLabel(snapshot.status)}
              </span>
            </div>
            <div className="mt-1 flex flex-wrap gap-1.5">
              <span className="rounded-full border border-line/70 bg-white/80 px-2 py-0.5 font-mono text-[11px] text-slate-500">
                {snapshot.callId}
              </span>
              {snapshot.namespace && snapshot.namespace.length > 0 ? (
                <span className="rounded-full border border-line/70 bg-white/80 px-2 py-0.5 font-mono text-[11px] text-slate-500">
                  {snapshot.namespace.join(" / ")}
                </span>
              ) : null}
            </div>
          </div>
        </header>

        <div className="grid gap-2">
          <ToolArgsSummary input={snapshot.input} />
          <ToolResultSummary snapshot={snapshot} />
        </div>

        <ToolCallRawData snapshot={snapshot} />
      </article>
    </li>
  );
}

function hasActiveTool(counts: Record<ToolCallDisplayStatus, number>): boolean {
  return counts.running > 0 || counts.waiting > 0 || counts.error > 0;
}

function toolGroupLabel(count: number): string {
  return `${count} 个工具调用`;
}

export function ToolCallList({
  toolCalls,
  title = "工具调用",
}: {
  toolCalls: ToolCallView[];
  title?: string;
}) {
  const counts = useToolStatusCounts(toolCalls);
  const active = hasActiveTool(counts);
  const contentId = useId();
  const [open, setOpen] = useState(true);

  if (toolCalls.length === 0) {
    return null;
  }

  return (
    <section
      className={cx("message-tool-group", active ? "is-active" : "is-complete")}
      data-testid="local-tool-group"
      data-active={active ? "true" : "false"}
    >
      <button
        type="button"
        className="message-tool-group-trigger"
        aria-expanded={open}
        aria-controls={contentId}
        onClick={() => setOpen((current) => !current)}
      >
        <span
          className="message-tool-group-loader"
          aria-label={active ? "工具组运行中" : "工具组已完成"}
          aria-live="polite"
        >
          {active ? <Loader2 size={15} className="assistant-spin" /> : <CheckCircle2 size={15} />}
        </span>
        <span className="message-tool-group-title">{toolGroupLabel(toolCalls.length)}</span>
        <span className="message-tool-group-context">{title}</span>
        <span className="message-tool-group-counts">
          {counts.running > 0 ? (
            <span className="status-badge is-running">{counts.running} 运行中</span>
          ) : null}
          {counts.waiting > 0 ? (
            <span className="status-badge is-waiting">{counts.waiting} 等待</span>
          ) : null}
          {counts.finished > 0 ? (
            <span className="status-badge is-completed">{counts.finished} 完成</span>
          ) : null}
          {counts.error > 0 ? (
            <span className="status-badge is-error">{counts.error} 失败</span>
          ) : null}
        </span>
        <ChevronDown
          size={15}
          className={cx("message-tool-group-chevron", open && "is-open")}
          aria-hidden="true"
        />
      </button>
      {open ? (
        <ol id={contentId} className="message-tool-group-content">
          {toolCalls.map((toolCall) => (
            <ToolCallCard key={toolCall.callId} toolCall={toolCall} />
          ))}
        </ol>
      ) : null}
    </section>
  );
}
