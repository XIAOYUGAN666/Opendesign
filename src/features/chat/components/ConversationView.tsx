import { useEffect, useMemo, useState } from "react";

import ConnectionBanner from "./ConnectionBanner";
import MessageEditor from "./MessageEditor";
import RetryPanel from "./RetryPanel";
import { runtimeClient, RuntimeClient } from "../services/runtimeClient";
import { RuntimeEventEnvelope, chatWsClient } from "../services/wsClient";
import { useConversationStore } from "../store/conversationStore";

type ConversationViewProps = {
  threadId: string;
  client?: RuntimeClient;
};

export default function ConversationView({ threadId, client }: ConversationViewProps) {
  const runtime = useMemo(() => client ?? runtimeClient, [client]);
  const [draft, setDraft] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [editingMessageId, setEditingMessageId] = useState<string | null>(null);

  const thread = useConversationStore((state) => state.threads[threadId]);
  const messages = thread?.messages ?? [];
  const ws = thread?.ws;
  const wsConnection = ws?.connection ?? "idle";
  const wsRecovered = ws?.recovered ?? false;
  const ensureThread = useConversationStore((state) => state.ensureThread);
  const addUserMessage = useConversationStore((state) => state.addUserMessage);
  const addAssistantMessage = useConversationStore((state) => state.addAssistantMessage);
  const upsertRun = useConversationStore((state) => state.upsertRun);
  const setWsConnection = useConversationStore((state) => state.setWsConnection);
  const setWsRecovered = useConversationStore((state) => state.setWsRecovered);
  const markLastEventSeq = useConversationStore((state) => state.markLastEventSeq);
  const markTerminalRunSeen = useConversationStore((state) => state.markTerminalRunSeen);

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

  useEffect(() => {
    ensureThread(threadId);
  }, [ensureThread, threadId]);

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
    const unsubscribe = chatWsClient.subscribe({
      threadId,
      runId: latestRun.run_id,
      lastEventSeq: initialSeq,
      token: "dev-local-key",
      tenantId: "demo-tenant",
      clientId: "web-console",
      userId: "dev-user",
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
    upsertRun,
  ]);

  return (
    <section data-testid="conversation-view">
      <ConnectionBanner connection={wsConnection} recovered={wsRecovered} />

      <ul data-testid="conversation-message-list">
        {messages.map((item) => (
          <li key={item.message_id} data-testid="conversation-message-item">
            <strong>{item.role}</strong>: {item.content}
            {item.role === "user" ? (
              <button
                type="button"
                data-testid={`conversation-edit-${item.message_id}`}
                disabled={submitting}
                onClick={() => setEditingMessageId(item.message_id)}
              >
                编辑
              </button>
            ) : null}
            {editingMessageId === item.message_id ? (
              <MessageEditor
                initialContent={item.content}
                disabled={submitting}
                onCancel={() => setEditingMessageId(null)}
                onSubmit={(next) => onEditMessage(item.message_id, next)}
              />
            ) : null}
          </li>
        ))}
      </ul>

      {latestRun?.status === "failed_retryable" ? (
        <RetryPanel
          runId={latestRun.run_id}
          retryCount={latestRun.retry_count}
          disabled={submitting}
          onRetry={onRetry}
        />
      ) : null}

      <div>
        <textarea
          data-testid="conversation-input"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder="输入追问内容"
        />
        <button data-testid="conversation-send" type="button" onClick={() => void onSubmit()} disabled={submitting}>
          {submitting ? "发送中" : "发送"}
        </button>
      </div>
    </section>
  );
}
