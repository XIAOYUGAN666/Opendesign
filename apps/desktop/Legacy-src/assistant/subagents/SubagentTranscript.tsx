import { useEffect, useRef, useState } from "react";
import {
  useMessages,
  useToolCalls,
  type AnyStream,
  type SubagentDiscoverySnapshot,
} from "@langchain/react";
import {
  automaticOpenForTransition,
  defaultOpenForStatus,
  type SubagentCardStatus,
} from "./subagentCardState";

type Props = {
  stream: AnyStream;
  subagent: SubagentDiscoverySnapshot;
};

type RawToolCall = {
  id?: string;
  name?: string;
  args?: unknown;
};

type RawMessage = {
  _getType?: () => string;
  type?: string;
  content?: unknown;
  id?: string;
  name?: string;
  tool_call_id?: string;
  tool_calls?: RawToolCall[];
  status?: "success" | "error" | string;
};

function messageType(message: RawMessage) {
  return typeof message._getType === "function"
    ? message._getType()
    : message.type;
}

function textFromContent(content: unknown): string {
  if (typeof content === "string") return content;
  if (Array.isArray(content)) {
    return content
      .map((part) => {
        if (typeof part === "string") return part;
        if (!part || typeof part !== "object") return "";
        const value = part as {
          type?: string;
          text?: unknown;
          reasoning?: unknown;
        };
        if (typeof value.text === "string") return value.text;
        if (typeof value.reasoning === "string") return value.reasoning;
        return "";
      })
      .filter(Boolean)
      .join("\n");
  }
  return "";
}

function formatValue(value: unknown) {
  if (typeof value === "string") return value;
  if (value === undefined) return "";
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

function ToolTrace({
  call,
  result,
  running,
}: {
  call: RawToolCall;
  result?: RawMessage;
  running: boolean;
}) {
  const status: SubagentCardStatus = result?.status === "error"
    ? "error"
    : result
      ? "complete"
      : running
        ? "running"
        : "complete";
  const [open, setOpen] = useState(() => defaultOpenForStatus(status));
  const previousStatus = useRef(status);

  useEffect(() => {
    const next = automaticOpenForTransition(previousStatus.current, status);
    previousStatus.current = status;
    if (next !== undefined) setOpen(next);
  }, [status]);

  const toolName = call.name ?? result?.name ?? "tool";
  const resultText = result ? textFromContent(result.content) || formatValue(result.content) : "";

  return (
    <div className="rounded-md border bg-background/40">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm"
      >
        <span className="font-mono">{toolName}</span>
        <span className="text-muted-foreground text-xs">{status}</span>
      </button>
      {open ? (
        <div className="space-y-2 border-t px-3 py-2 text-xs">
          <div>
            <p className="text-muted-foreground mb-1">Arguments</p>
            <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded bg-muted/50 p-2">
              {formatValue(call.args)}
            </pre>
          </div>
          {result ? (
            <div>
              <p className="text-muted-foreground mb-1">Result</p>
              <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded bg-muted/50 p-2">
                {resultText}
              </pre>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function TranscriptMessage({
  message,
  resultsByCallId,
  running,
}: {
  message: RawMessage;
  resultsByCallId: Map<string, RawMessage>;
  running: boolean;
}) {
  const type = messageType(message);
  const text = textFromContent(message.content);

  if (type === "human") {
    return text ? <p className="rounded-md bg-muted/40 p-2 text-sm whitespace-pre-wrap">{text}</p> : null;
  }

  if (type !== "ai") return null;

  return (
    <div className="space-y-2 py-1">
      {text ? <p className="text-sm whitespace-pre-wrap">{text}</p> : null}
      {message.tool_calls?.map((call, index) => (
        <ToolTrace
          key={call.id ?? `${message.id ?? "tool"}-${index}`}
          call={call}
          result={call.id ? resultsByCallId.get(call.id) : undefined}
          running={running}
        />
      ))}
    </div>
  );
}

/**
 * `useMessages` is the upstream, namespace-aware Deep Agents selector. We
 * intentionally render its LangChain messages directly instead of feeding a
 * partially streamed subagent trace into assistant-ui's external-message
 * converter: a ToolMessage may temporarily arrive before its matching AI
 * tool-call delta, and the converter correctly rejects that incomplete pair.
 */
export function SubagentTranscript({ stream, subagent }: Props) {
  const messages = useMessages(stream, subagent) as RawMessage[];
  const toolCalls = useToolCalls(stream, subagent);
  const resultsByCallId = new Map(
    messages
      .filter((message) => messageType(message) === "tool" && message.tool_call_id)
      .map((message) => [message.tool_call_id as string, message]),
  );

  return (
    <section
      aria-label={`${subagent.name} transcript`}
      data-tool-call-count={toolCalls.length}
      className="flex flex-col gap-2"
    >
      {messages.map((message, index) => (
        <TranscriptMessage
          key={message.id ?? `${messageType(message) ?? "message"}-${index}`}
          message={message}
          resultsByCallId={resultsByCallId}
          running={subagent.status === "running"}
        />
      ))}
    </section>
  );
}
