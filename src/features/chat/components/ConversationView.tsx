import { useEffect, useMemo, useState } from "react";

import MessageEditor from "./MessageEditor";
import { runtimeClient, RuntimeClient } from "../services/runtimeClient";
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

  const messages = useConversationStore((state) => state.threads[threadId]?.messages ?? []);
  const ensureThread = useConversationStore((state) => state.ensureThread);
  const addUserMessage = useConversationStore((state) => state.addUserMessage);
  const addAssistantMessage = useConversationStore((state) => state.addAssistantMessage);
  const upsertRun = useConversationStore((state) => state.upsertRun);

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

  return (
    <section data-testid="conversation-view">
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
