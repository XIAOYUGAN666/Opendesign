import { FormEvent, KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";
import type { BaseMessage } from "@langchain/core/messages";
import { AIMessage, HumanMessage } from "@langchain/core/messages";
import { useStream } from "@langchain/react";
import { CheckCircle2, Loader2, PanelLeft, Plus, SendHorizontal, Square } from "lucide-react";

import MarkdownMessage from "../features/chat/components/MarkdownMessage";
import "./ChatLayout.css";

type AgentState = {
  messages: unknown[];
};

type ToolCallView = {
  id: string;
  call?: {
    name?: string;
    args?: unknown;
    id?: string;
  };
  result?: {
    content?: unknown;
    status?: string;
  };
  state?: "pending" | "completed" | "error";
};

const THREAD_STORAGE_KEY = "opendesign.langgraph.thread_id";
const ASSISTANT_ID = import.meta.env.VITE_LANGGRAPH_ASSISTANT_ID || "agent";
const AGENT_SERVER_URL = import.meta.env.VITE_LANGGRAPH_API_URL || "http://localhost:2024";

function loadStoredThreadId(): string | null {
  const value = window.localStorage.getItem(THREAD_STORAGE_KEY);
  return value && value.trim() ? value : null;
}

function isNotFoundError(error: unknown): boolean {
  const text = error instanceof Error ? error.message : String(error ?? "");
  return text.includes("404") || text.toLowerCase().includes("not found");
}

function messageText(message: BaseMessage): string {
  const content = message.content;
  if (typeof content === "string") {
    return content;
  }
  if (Array.isArray(content)) {
    return content
      .map((part) => {
        if (typeof part === "string") {
          return part;
        }
        if (part && typeof part === "object" && "text" in part) {
          return String((part as { text?: unknown }).text ?? "");
        }
        return "";
      })
      .filter(Boolean)
      .join("\n");
  }
  return String(content ?? "");
}

function isHumanMessage(message: BaseMessage): boolean {
  return HumanMessage.isInstance(message) || (message as { type?: string }).type === "human";
}

function isAiMessage(message: BaseMessage): boolean {
  return AIMessage.isInstance(message) || (message as { type?: string }).type === "ai";
}

function shortThreadId(threadId: string | null): string {
  if (!threadId) {
    return "新线程";
  }
  return threadId.length > 12 ? `${threadId.slice(0, 8)}...${threadId.slice(-4)}` : threadId;
}

function formatToolValue(value: unknown): string {
  if (typeof value === "string") {
    return value;
  }
  return JSON.stringify(value ?? {}, null, 2);
}

function ToolCallItem({ toolCall }: { toolCall: ToolCallView }) {
  const status = toolCall.state ?? "pending";

  return (
    <li className={`run-timeline-item is-tool-${status}`} data-testid="run-timeline-item">
      <div className="run-timeline-title">
        <span>调用工具: {toolCall.call?.name ?? "tool"}</span>
        <span>{status}</span>
      </div>
      <div className="run-timeline-meta">
        <span>{toolCall.call?.id ?? toolCall.id}</span>
      </div>
      <div>{formatToolValue(toolCall.call?.args)}</div>
      {toolCall.result ? <div>{formatToolValue(toolCall.result.content)}</div> : null}
    </li>
  );
}

export function ChatLayout() {
  const [threadId, setThreadId] = useState<string | null>(() => loadStoredThreadId());
  const [draft, setDraft] = useState("");
  const [submitError, setSubmitError] = useState("");
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const stream = useStream<AgentState>({
    apiUrl: AGENT_SERVER_URL,
    assistantId: ASSISTANT_ID,
    transport: "sse",
    threadId,
    initialValues: { messages: [] },
    onThreadId: (nextThreadId) => {
      window.localStorage.setItem(THREAD_STORAGE_KEY, nextThreadId);
      setThreadId(nextThreadId);
    },
  });

  const messages = stream.messages as BaseMessage[];
  const toolCalls = ((stream as unknown as { toolCalls?: ToolCallView[] }).toolCalls ?? []);

  const latestRunLabel = useMemo(() => {
    if (stream.isLoading) {
      return "流式生成中";
    }
    if (stream.error) {
      return "运行异常";
    }
    return "空闲";
  }, [stream.error, stream.isLoading]);

  useEffect(() => {
    const element = scrollRef.current;
    if (!element) {
      return;
    }
    element.scrollTo({ top: element.scrollHeight, behavior: "smooth" });
  }, [messages, stream.isLoading]);

  useEffect(() => {
    if (!isNotFoundError(stream.error)) {
      return;
    }
    window.localStorage.removeItem(THREAD_STORAGE_KEY);
    setThreadId(null);
    setSubmitError("");
  }, [stream.error]);

  async function submitMessage(): Promise<void> {
    const content = draft.trim();
    if (!content || stream.isLoading) {
      return;
    }

    setDraft("");
    setSubmitError("");
    try {
      await (stream.submit as (values: unknown, options?: unknown) => Promise<void>)(
        {
          messages: [{ type: "human", content }],
        },
        {
          multitaskStrategy: "enqueue",
        },
      );
    } catch (error) {
      const message = error instanceof Error ? error.message : "提交失败";
      setSubmitError(message);
    }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    void submitMessage();
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>): void {
    if (event.key !== "Enter" || event.shiftKey) {
      return;
    }
    event.preventDefault();
    void submitMessage();
  }

  function startNewThread(): void {
    window.localStorage.removeItem(THREAD_STORAGE_KEY);
    setThreadId(null);
    setDraft("");
    setSubmitError("");
  }

  return (
    <section className="langgraph-chat-layout">
      <aside className="chat-sider">
        <div className="sider-header">
          <button type="button" className="new-chat-btn" onClick={startNewThread}>
            <Plus size={16} />
            <span>新聊天</span>
          </button>
        </div>
        <div className="sider-content">
          <div className="sider-section-title">Agent Server</div>
          <div className="thread-summary is-active">
            <div>Assistant</div>
            <span>{ASSISTANT_ID}</span>
          </div>
          <div className="thread-summary">
            <div>Thread</div>
            <span>{shortThreadId(threadId)}</span>
          </div>
        </div>
      </aside>

      <main className="chat-main-content">
        <header className="chat-header">
          <div className="chat-header-title">
            <PanelLeft size={18} />
            <h1>OpenDesign Agent</h1>
          </div>
        </header>

        <div className="assistant-thread-body">
          <section className="assistant-thread-main">
            <div className="assistant-thread-scroll" ref={scrollRef}>
              {messages.length === 0 ? (
                <div className="assistant-empty-state">
                  <div className="assistant-empty-mark">OD</div>
                  <h2>OpenDesign Agent</h2>
                  <p>工程分析、设计推演和技术问答。</p>
                </div>
              ) : null}

              <ul className="assistant-message-list" data-testid="conversation-message-list">
                {messages.map((message, index) => {
                  const isUser = isHumanMessage(message);
                  const isAssistant = isAiMessage(message);
                  if (!isUser && !isAssistant) {
                    return null;
                  }
                  return (
                    <li
                      key={message.id ?? `${(message as { type?: string }).type ?? "message"}-${index}`}
                      className={`assistant-message-row ${isUser ? "is-user" : "is-assistant"}`}
                      data-testid="conversation-message-item"
                    >
                      <div className="assistant-message-avatar">{isUser ? "你" : "AI"}</div>
                      <article className="assistant-message">
                        <header className="assistant-message-header">
                          <span>{isUser ? "你" : "OpenDesign"}</span>
                        </header>
                        <div className="assistant-message-content">
                          <MarkdownMessage content={messageText(message)} />
                        </div>
                      </article>
                    </li>
                  );
                })}
              </ul>
            </div>
          </section>

          <aside className="assistant-inspector" aria-label="运行状态">
            <div className="assistant-inspector-header">
              <div>
                <h2>运行状态</h2>
                <p>{latestRunLabel}</p>
              </div>
              <div className={`assistant-ws-pill ${stream.isLoading ? "is-connected" : ""}`}>
                {stream.isLoading ? <Loader2 size={13} className="assistant-spin" /> : <CheckCircle2 size={13} />}
                <span>{stream.isLoading ? "streaming" : "ready"}</span>
              </div>
            </div>

            <section className="assistant-run-card" data-testid="assistant-run-card">
              <div className="assistant-run-card-icon">
                {stream.isLoading ? <Loader2 size={16} className="assistant-spin" /> : <Square size={14} />}
              </div>
              <div>
                <div className="assistant-run-card-title">
                  {latestRunLabel}
                  <span>{toolCalls.length} tools</span>
                </div>
                <div className="assistant-run-card-meta">{threadId ?? "waiting for thread"}</div>
              </div>
            </section>

            {stream.error ? (
              <div className="chat-runtime-error">{String(stream.error)}</div>
            ) : null}
            {submitError ? <div className="chat-runtime-error">{submitError}</div> : null}

            <section className="run-timeline" data-testid="run-timeline">
              {toolCalls.length > 0 ? (
                <ol>
                  {toolCalls.map((toolCall) => (
                    <ToolCallItem key={toolCall.id} toolCall={toolCall} />
                  ))}
                </ol>
              ) : (
                <div className="assistant-inspector-empty">暂无工具调用</div>
              )}
            </section>
          </aside>
        </div>

        <form className="assistant-composer" onSubmit={onSubmit}>
          <div className="assistant-composer-box">
            <textarea
              data-testid="conversation-input"
              value={draft}
              rows={1}
              onKeyDown={onKeyDown}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="输入追问内容"
            />
            <button
              className="assistant-send-button"
              data-testid="conversation-send"
              type="submit"
              disabled={stream.isLoading || !draft.trim()}
              aria-label={stream.isLoading ? "生成中" : "发送"}
              title={stream.isLoading ? "生成中" : "发送"}
            >
              {stream.isLoading ? <Loader2 size={17} className="assistant-spin" /> : <SendHorizontal size={17} />}
            </button>
          </div>
        </form>
      </main>
    </section>
  );
}
