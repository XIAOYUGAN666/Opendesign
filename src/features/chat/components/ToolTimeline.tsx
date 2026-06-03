import { useEffect, useState } from "react";
import { Copy } from "lucide-react";

import {
  errorMessage,
  formatToolValue,
  isWebSearchTool,
  normalizeToolOutput,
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
import type { MessageDerivedToolCall, ToolCallView } from "../types";
import "./tool-timeline.css";

function isMessageDerivedToolCall(toolCall: ToolCallView): toolCall is MessageDerivedToolCall {
  return (toolCall as { source?: unknown }).source === "message";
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

  return {
    callId: toolCall.callId,
    name: toolCall.name,
    input: toolCall.input,
    status: "running",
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

    void toolCall.output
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

    void toolCall.status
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

    void toolCall.error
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

    return () => {
      cancelled = true;
    };
  }, [toolCall]);

  return snapshot;
}

function ToolCallSummary({ snapshot }: { snapshot: ToolCallSnapshot }) {
  const query = toolQuery(snapshot.input, snapshot.output);
  const results = searchResults(snapshot.output);
  const answer = searchAnswer(snapshot.error ?? snapshot.output);

  if (isWebSearchTool(snapshot.name)) {
    return (
      <div className="tool-call-summary-card">
        {query ? (
          <div className="tool-call-summary-row">
            <span>查询</span>
            <strong>{query}</strong>
          </div>
        ) : null}
        {snapshot.status === "running" && !snapshot.output ? (
          <div className="tool-call-pending">正在检索网页结果</div>
        ) : null}
        {results.length > 0 ? (
          <ol className="tool-search-results">
            {results.slice(0, 4).map((result, index) => (
              <li key={`${result.url ?? result.title ?? "result"}-${index}`}>
                <div>
                  {result.title ? <strong>{result.title}</strong> : null}
                  {result.url ? <span>{result.url}</span> : null}
                </div>
                {result.content ? <p>{truncateText(result.content)}</p> : null}
              </li>
            ))}
          </ol>
        ) : null}
        {results.length === 0 && answer ? (
          <p className="tool-call-summary-answer">{answer}</p>
        ) : null}
        {snapshot.status === "finished" && results.length === 0 && snapshot.output && !answer ? (
          <p className="tool-call-summary-empty">工具已返回结果，但没有可摘要的网页条目。</p>
        ) : null}
      </div>
    );
  }

  return (
    <div className="tool-call-summary-card">
      {query ? (
        <div className="tool-call-summary-row">
          <span>输入</span>
          <strong>{query}</strong>
        </div>
      ) : null}
      {snapshot.status === "running" && !snapshot.output ? (
        <div className="tool-call-pending">等待工具输出</div>
      ) : null}
      {snapshot.output !== undefined || snapshot.error ? (
        <pre>{formatToolValue(withoutVerboseFields(snapshot.error ?? snapshot.output))}</pre>
      ) : null}
    </div>
  );
}

function ToolCallItem({ toolCall }: { toolCall: ToolCallView }) {
  const snapshot = useToolCallSnapshot(toolCall);
  const statusClass = toolStatusClass(snapshot.status);
  const label = toolStatusLabel(snapshot.status);
  const dlubalSummary = parseDlubalToolSummary(snapshot);
  const hasOutput = snapshot.output !== undefined || Boolean(snapshot.error);

  return (
    <li className={`run-timeline-item is-tool-${statusClass}`} data-testid="run-timeline-item">
      <span className="run-timeline-dot" aria-hidden="true" />
      <div className="run-timeline-title">
        <span>调用工具</span>
        <strong>{snapshot.name}</strong>
        <span className={`status-badge is-${statusClass}`}>{label}</span>
      </div>
      <div className="run-timeline-meta">
        <span>{snapshot.callId}</span>
        {snapshot.namespace && snapshot.namespace.length > 0 ? (
          <span>{snapshot.namespace.join(" / ")}</span>
        ) : null}
      </div>
      {dlubalSummary ? (
        <div className="dlubal-tool-summary" data-testid="dlubal-tool-summary">
          {dlubalSummary.query ? (
            <div>
              <span>Query</span>
              <strong>{dlubalSummary.query}</strong>
            </div>
          ) : null}
          {dlubalSummary.status ? (
            <div>
              <span>Status</span>
              <strong>{dlubalSummary.status}</strong>
            </div>
          ) : null}
          {dlubalSummary.citations.length > 0 ? (
            <div>
              <span>Sources</span>
              <ul>
                {dlubalSummary.citations.map((citation) => (
                  <li key={citation}>{citation}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {dlubalSummary.error ? (
            <div className="is-error">
              <span>Error</span>
              <strong>{dlubalSummary.error}</strong>
            </div>
          ) : null}
        </div>
      ) : null}
      {dlubalSummary ? null : <ToolCallSummary snapshot={snapshot} />}
      {hasOutput || snapshot.input !== undefined ? (
        <ToolCallRawData hasOutput={hasOutput} snapshot={snapshot} />
      ) : null}
    </li>
  );
}

export function ToolCallList({
  toolCalls,
  title = "工具调用",
}: {
  toolCalls: ToolCallView[];
  title?: string;
}) {
  if (toolCalls.length === 0) {
    return null;
  }

  return (
    <section className="run-timeline inline-tool-stack" data-testid="run-timeline">
      <header className="run-timeline-header">
        <div>
          <span>{title}</span>
          <strong>{toolCalls.length} 次调用</strong>
        </div>
      </header>
      <ol>
        {toolCalls.map((toolCall) => (
          <ToolCallItem key={toolCall.callId} toolCall={toolCall} />
        ))}
      </ol>
    </section>
  );
}

function ToolCallRawData({
  hasOutput,
  snapshot,
}: {
  hasOutput: boolean;
  snapshot: ToolCallSnapshot;
}) {
  const [open, setOpen] = useState(false);

  function copyRawValue(value: unknown): void {
    const text = formatToolValue(withoutVerboseFields(value));
    void navigator.clipboard?.writeText(text);
  }

  return (
    <details className="tool-call-raw" open={open}>
      <summary
        onClick={(event) => {
          event.preventDefault();
          setOpen((current) => !current);
        }}
      >
        原始数据
      </summary>
      {open ? <div className="tool-call-io-grid">
        <section className="tool-call-io-panel">
          <header>
            <span>输入</span>
            <button type="button" onClick={() => copyRawValue(snapshot.input)}>
              <Copy size={12} />
              复制输入
            </button>
          </header>
          <pre>{formatToolValue(withoutVerboseFields(snapshot.input))}</pre>
        </section>
        <section
          className={`tool-call-io-panel ${!hasOutput && snapshot.status === "running" ? "is-streaming" : ""}`}
        >
          <header>
            <span>{snapshot.status === "error" ? "错误" : "输出"}</span>
            <button
              type="button"
              disabled={!hasOutput}
              onClick={() => copyRawValue(snapshot.error ?? snapshot.output)}
            >
              <Copy size={12} />
              复制输出
            </button>
          </header>
          {hasOutput ? (
            <pre>{formatToolValue(withoutVerboseFields(snapshot.error ?? snapshot.output))}</pre>
          ) : snapshot.status === "running" ? (
            <div className="tool-call-pending">等待工具输出</div>
          ) : (
            <pre>{formatToolValue("工具已完成，未返回可展示结果。")}</pre>
          )}
        </section>
      </div> : null}
    </details>
  );
}
