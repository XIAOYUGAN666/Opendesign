import { FormEvent, KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";
import { CheckCircle2, Loader2, Pencil, RotateCcw, SendHorizontal, Wifi } from "lucide-react";

import ConnectionBanner from "./ConnectionBanner";
import MessageEditor from "./MessageEditor";
import RetryPanel from "./RetryPanel";
import RunTimeline from "./RunTimeline";
import { runtimeClient, RuntimeClient } from "../services/runtimeClient";
import { getChatWsAuthParams } from "../services/runtimeConfig";
import { RuntimeEventEnvelope, chatWsClient } from "../services/wsClient";
import { useConversationStore } from "../store/conversationStore";
import "./ConversationView.css";

type ConversationViewProps = {
  threadId: string;
  client?: RuntimeClient;
};

export default function ConversationView({ threadId, client }: ConversationViewProps) {
  const runtime = useMemo(() => client ?? runtimeClient, [client]);
  const [draft, setDraft] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [editingMessageId, setEditingMessageId] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const thread = useConversationStore((state) => state.threads[threadId]);
  const messages = thread?.messages ?? [];
  const ws = thread?.ws;
  const wsConnection = ws?.connection ?? "idle";
  const wsRecovered = ws?.recovered ?? false;
  const ensureThread = useConversationStore((state) => state.ensureThread);
  const setThreadMessages = useConversationStore((state) => state.setThreadMessages);
  const addUserMessage = useConversationStore((state) => state.addUserMessage);
  const addAssistantMessage = useConversationStore((state) => state.addAssistantMessage);
  const upsertRun = useConversationStore((state) => state.upsertRun);
  const setWsConnection = useConversationStore((state) => state.setWsConnection);
  const setWsRecovered = useConversationStore((state) => state.setWsRecovered);
  const markLastEventSeq = useConversationStore((state) => state.markLastEventSeq);
  const markTerminalRunSeen = useConversationStore((state) => state.markTerminalRunSeen);
  const appendRuntimeEvent = useConversationStore((state) => state.appendRuntimeEvent);

  const latestRun = useMemo(() => {
    if (!thread) {
      return null;
    }
    const runs = Object.values(thread.runs);
    if (!runs.length) {
      return null;
    }
    return runs[runs.length - 1] ?? null;
  }, [thread]);

  const latestRunEvents = useMemo(() => {
    if (!thread || !latestRun) {
      return [];
    }
    return thread.events.filter((event) => event.run_id === latestRun.run_id).slice(-8);
  }, [latestRun, thread]);

  useEffect(() => {
    const element = scrollRef.current;
    if (!element) {
      return;
    }
    if (typeof element.scrollTo === "function") {
      element.scrollTo({
        top: element.scrollHeight,
        behavior: "smooth",
      });
      return;
    }
    element.scrollTop = element.scrollHeight;
  }, [messages.length, latestRun?.status]);

  useEffect(() => {
    ensureThread(threadId);
    let cancelled = false;

    async function loadMessages(): Promise<void> {
      const current = useConversationStore.getState().threads[threadId];
      if (current && current.messages.length > 0) {
        return;
      }
      const payload = await runtime.listMessages(threadId);
      if (cancelled) {
        return;
      }
      const latest = useConversationStore.getState().threads[threadId];
      if (latest && latest.messages.length > 0) {
        return;
      }
      setThreadMessages(
        threadId,
        payload.items.map((item) => ({
          message_id: item.message_id,
          thread_id: item.thread_id,
          role: item.role,
          content: item.content,
          created_at: item.created_at,
        })),
      );
    }

    void loadMessages();
    return () => {
      cancelled = true;
    };
  }, [ensureThread, runtime, setThreadMessages, threadId]);

  async function onSubmit(): Promise<void> {
    const message = draft.trim();
    if (!message || submitting) {
      return;
    }

    setDraft("");
    setSubmitting(true);
    addUserMessage(threadId, message);

    try {
      const status = await runtime.submitTurn(threadId, message);
      upsertRun(threadId, {
        run_id: status.run_id,
        status: status.status,
        current_step_seq: status.current_step_seq,
        retry_count: status.retry_count,
        trace_id: status.trace_id,
        final_answer: status.final_answer,
      });

      if (status.final_answer && status.final_answer.trim()) {
        addAssistantMessage(threadId, status.final_answer, status.run_id);
      }
    } catch (error) {
      const messageText = error instanceof Error ? error.message : "提交失败";
      addAssistantMessage(threadId, `请求失败: ${messageText}`);
    } finally {
      setSubmitting(false);
    }
  }

  function handleSubmit(event?: FormEvent<HTMLFormElement>): void {
    event?.preventDefault();
    void onSubmit();
  }

  function handleComposerKeyDown(event: KeyboardEvent<HTMLTextAreaElement>): void {
    if (event.key !== "Enter" || event.shiftKey) {
      return;
    }
    event.preventDefault();
    void onSubmit();
  }

  async function onEditMessage(messageId: string, nextContent: string): Promise<void> {
    if (!nextContent.trim()) {
      return;
    }

    setSubmitting(true);
    try {
      const status = await runtime.editAndRerun(threadId, messageId, nextContent);
      addUserMessage(threadId, nextContent, status.run_id);
      upsertRun(threadId, {
        run_id: status.run_id,
        status: status.status,
        current_step_seq: status.current_step_seq,
        retry_count: status.retry_count,
        trace_id: status.trace_id,
        final_answer: status.final_answer,
      });

      if (status.final_answer && status.final_answer.trim()) {
        addAssistantMessage(threadId, status.final_answer, status.run_id);
      }
      setEditingMessageId(null);
    } catch (error) {
      const messageText = error instanceof Error ? error.message : "编辑重算失败";
      addAssistantMessage(threadId, `编辑重算失败: ${messageText}`);
    } finally {
      setSubmitting(false);
    }
  }

  async function onRetry(mode: "same_input" | "rewrite_input", message?: string): Promise<void> {
    if (!latestRun) {
      return;
    }

    setSubmitting(true);
    try {
      const status = await runtime.retryRun(threadId, latestRun.run_id, mode, message);
      upsertRun(threadId, {
        run_id: status.run_id,
        status: status.status,
        current_step_seq: status.current_step_seq,
        retry_count: status.retry_count,
        trace_id: status.trace_id,
        final_answer: status.final_answer,
      });

      if (status.final_answer && status.final_answer.trim()) {
        addAssistantMessage(threadId, status.final_answer, status.run_id);
      }
    } catch (error) {
      const messageText = error instanceof Error ? error.message : "重试失败";
      addAssistantMessage(threadId, `重试失败: ${messageText}`);
    } finally {
      setSubmitting(false);
    }
  }

  function onRuntimeEvent(event: RuntimeEventEnvelope): void {
    markLastEventSeq(threadId, event.event_seq);
    appendRuntimeEvent(threadId, event);

    if (event.event_type === "step.progress") {
      const existing = useConversationStore.getState().threads[threadId]?.runs[event.run_id];
      if (existing) {
        upsertRun(threadId, {
          ...existing,
          current_step_seq: Math.max(existing.current_step_seq, 1),
          trace_id: event.trace_id,
        });
      }
      return;
    }

    if (event.event_type === "final.answer") {
      if (!markTerminalRunSeen(threadId, event.run_id)) {
        return;
      }
      const payload = event.payload as { answer?: unknown };
      const answer = typeof payload.answer === "string" ? payload.answer : null;
      const existing = useConversationStore.getState().threads[threadId]?.runs[event.run_id];
      upsertRun(threadId, {
        run_id: event.run_id,
        status: "completed",
        current_step_seq: existing?.current_step_seq ?? 0,
        retry_count: existing?.retry_count ?? 0,
        trace_id: event.trace_id,
        final_answer: answer,
      });
      if (answer && existing?.final_answer !== answer) {
        addAssistantMessage(threadId, answer, event.run_id);
      }
      return;
    }

    if (event.event_type === "task.failed" || event.event_type === "error" || event.event_type === "cancel_ack") {
      if (!markTerminalRunSeen(threadId, event.run_id)) {
        return;
      }
      const payload = event.payload as { retryable?: unknown };
      const retryable = Boolean(payload.retryable);
      const status =
        event.event_type === "cancel_ack"
          ? "cancelled"
          : retryable
            ? "failed_retryable"
            : "failed_terminal";
      const existing = useConversationStore.getState().threads[threadId]?.runs[event.run_id];
      upsertRun(threadId, {
        run_id: event.run_id,
        status,
        current_step_seq: existing?.current_step_seq ?? 0,
        retry_count: existing?.retry_count ?? 0,
        trace_id: event.trace_id,
        final_answer: existing?.final_answer ?? null,
      });
    }
  }

  useEffect(() => {
    if (!latestRun?.run_id) {
      return;
    }

    setWsRecovered(threadId, false);
    const initialSeq = useConversationStore.getState().threads[threadId]?.ws.last_event_seq ?? 0;
    const auth = getChatWsAuthParams();
    const unsubscribe = chatWsClient.subscribe({
      threadId,
      runId: latestRun.run_id,
      lastEventSeq: initialSeq,
      token: auth.token,
      tenantId: auth.tenantId,
      clientId: auth.clientId,
      userId: auth.userId,
      onResumeAck: (event) => {
        const replayCount = Number((event.payload as { replay_count?: unknown }).replay_count ?? 0);
        setWsRecovered(threadId, replayCount > 0);
      },
      onStateChange: (state) => {
        if (state === "closed") {
          setWsConnection(threadId, "idle");
          return;
        }
        setWsConnection(threadId, state);
      },
      onError: () => {
        setWsConnection(threadId, "error");
      },
      onEvent: onRuntimeEvent,
    });

    return () => {
      unsubscribe();
    };
  }, [
    latestRun?.run_id,
    setWsConnection,
    setWsRecovered,
    threadId,
    addAssistantMessage,
    markLastEventSeq,
    markTerminalRunSeen,
    appendRuntimeEvent,
    upsertRun,
  ]);

  return (
    <section className="assistant-thread" data-testid="conversation-view">
      <div className="assistant-thread-status">
        <ConnectionBanner connection={wsConnection} recovered={wsRecovered} />
      </div>

      <div className="assistant-thread-scroll" ref={scrollRef}>
        {messages.length === 0 ? (
          <div className="assistant-empty-state">
            <div className="assistant-empty-mark">OD</div>
            <h1>OpenDesign Agent</h1>
            <p>请输入工程问题，系统会保留当前线程上下文并展示运行状态。</p>
          </div>
        ) : null}

        <ul className="assistant-message-list" data-testid="conversation-message-list">
          {messages.map((item) => {
            const isUser = item.role === "user";
            return (
              <li
                key={item.message_id}
                className={`assistant-message-row ${isUser ? "is-user" : "is-assistant"}`}
                data-testid="conversation-message-item"
              >
                <div className="assistant-message-avatar">{isUser ? "你" : "AI"}</div>
                <article className="assistant-message">
                  <header className="assistant-message-header">
                    <span>{isUser ? "你" : "OpenDesign"}</span>
                    {isUser ? (
                      <button
                        type="button"
                        className="assistant-icon-button"
                        data-testid={`conversation-edit-${item.message_id}`}
                        disabled={submitting}
                        onClick={() => setEditingMessageId(item.message_id)}
                        title="编辑并重算"
                        aria-label="编辑并重算"
                      >
                        <Pencil size={15} />
                      </button>
                    ) : null}
                  </header>
                  <div className="assistant-message-content">{item.content}</div>
                  {editingMessageId === item.message_id ? (
                    <MessageEditor
                      initialContent={item.content}
                      disabled={submitting}
                      onCancel={() => setEditingMessageId(null)}
                      onSubmit={(next) => onEditMessage(item.message_id, next)}
                    />
                  ) : null}
                </article>
              </li>
            );
          })}
        </ul>

        {latestRun ? (
          <aside className="assistant-run-card" data-testid="assistant-run-card">
            <div className="assistant-run-card-icon">
              {submitting || latestRun.status === "running" || latestRun.status === "queued" ? (
                <Loader2 size={16} className="assistant-spin" />
              ) : latestRun.status === "completed" ? (
                <CheckCircle2 size={16} />
              ) : (
                <RotateCcw size={16} />
              )}
            </div>
            <div>
              <div className="assistant-run-card-title">
                {latestRun.status}
                <span>step {latestRun.current_step_seq}</span>
              </div>
              <div className="assistant-run-card-meta">trace {latestRun.trace_id}</div>
            </div>
            <div className={`assistant-ws-pill is-${wsConnection}`}>
              <Wifi size={13} />
              <span>{wsConnection}</span>
            </div>
          </aside>
        ) : null}

        {latestRunEvents.length > 0 ? <RunTimeline events={latestRunEvents} /> : null}

        {latestRun?.status === "failed_retryable" ? (
          <RetryPanel
            runId={latestRun.run_id}
            retryCount={latestRun.retry_count}
            disabled={submitting}
            onRetry={onRetry}
          />
        ) : null}
      </div>

      <form className="assistant-composer" onSubmit={handleSubmit}>
        <div className="assistant-composer-box">
          <textarea
            data-testid="conversation-input"
            value={draft}
            rows={1}
            onKeyDown={handleComposerKeyDown}
            onChange={(event) => setDraft(event.target.value)}
            placeholder="输入追问内容"
          />
          <button
            className="assistant-send-button"
            data-testid="conversation-send"
            type="submit"
            disabled={submitting || !draft.trim()}
            aria-label={submitting ? "发送中" : "发送"}
            title={submitting ? "发送中" : "发送"}
          >
            {submitting ? <Loader2 size={17} className="assistant-spin" /> : <SendHorizontal size={17} />}
          </button>
        </div>
      </form>
    </section>
  );
}
