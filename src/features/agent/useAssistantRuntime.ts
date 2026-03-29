import { useCallback, useEffect, useMemo, useState } from 'react';

import {
  type AppendMessage,
  type ThreadMessageLike,
  useExternalStoreRuntime,
} from '@assistant-ui/react';

import { useAgentRuntime } from '../../hooks/useAgentRuntime';
import { getSessionHistory } from './api';
import type { AgentWsEvent } from './ws';

const DEFAULT_MODEL = 'openai:gpt-4.1-mini';

function newSessionId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return `session_${crypto.randomUUID().replace(/-/g, '').slice(0, 12)}`;
  }
  return `session_${Date.now().toString(16)}`;
}

function toTextMessage(role: 'user' | 'assistant', text: string): ThreadMessageLike {
  return {
    role,
    content: [{ type: 'text', text }],
  } as ThreadMessageLike;
}

function extractUserText(message: AppendMessage): string {
  return message.content
    .filter((part) => part.type === 'text')
    .map((part) => part.text)
    .join('')
    .trim();
}

function mergeEventMessage(prev: ThreadMessageLike[], event: AgentWsEvent): ThreadMessageLike[] {
  if (event.type === 'progress') {
    const eventRecord = event as unknown as Record<string, unknown>;
    const toolState =
      typeof eventRecord.tool_state === 'object' && eventRecord.tool_state !== null
        ? (eventRecord.tool_state as Record<string, unknown>)
        : null;
    const toolName =
      toolState !== null ? String(toolState.tool_name ?? 'runtime_step') : 'runtime_step';
    const inputSummary = toolState !== null ? String(toolState.input_summary ?? '') : '';
    const progressMessage = typeof eventRecord.message === 'string' ? eventRecord.message : '正在执行任务...';

    return [
      ...prev,
      {
        role: 'assistant',
        content: [
          { type: 'text', text: progressMessage },
          {
            type: 'tool-call',
            toolCallId: `tool_${event.seq ?? Date.now()}`,
            toolName,
            args: { input_summary: inputSummary },
            result: 'running',
          },
        ],
      } as ThreadMessageLike,
    ];
  }

  if (event.type === 'result') {
    const eventRecord = event as unknown as Record<string, unknown>;
    const output = typeof eventRecord.output === 'string' ? eventRecord.output : '任务完成';
    return [...prev, toTextMessage('assistant', output)];
  }

  if (event.type === 'error') {
    const eventRecord = event as unknown as Record<string, unknown>;
    const message = typeof eventRecord.message === 'string' ? eventRecord.message : String(eventRecord.code ?? 'UNKNOWN');
    return [...prev, toTextMessage('assistant', `执行失败: ${message}`)];
  }

  if (event.type === 'cancel_ack') {
    const eventRecord = event as unknown as Record<string, unknown>;
    const message = typeof eventRecord.message === 'string' ? eventRecord.message : '任务已取消';
    return [...prev, toTextMessage('assistant', message)];
  }

  return prev;
}

export function useAssistantRuntime() {
  const { taskId, status, events, isConnected, queuePosition, actions } = useAgentRuntime();
  const [sessionId] = useState<string>(() => {
    if (typeof window === 'undefined') {
      return newSessionId();
    }
    const existing = window.localStorage.getItem('assistant.runtime.session_id')?.trim();
    if (existing) {
      return existing;
    }
    const next = newSessionId();
    window.localStorage.setItem('assistant.runtime.session_id', next);
    return next;
  });
  const [threadMessages, setThreadMessages] = useState<ThreadMessageLike[]>([]);

  useEffect(() => {
    let cancelled = false;
    const loadHistory = async () => {
      try {
        const history = await getSessionHistory(sessionId);
        if (cancelled) {
          return;
        }
        const restored = history.messages.map((item) =>
          toTextMessage(item.role === 'assistant' ? 'assistant' : 'user', item.content),
        );
        setThreadMessages(restored);
      } catch {
        // Ignore first-load miss and continue with empty thread.
      }
    };
    void loadHistory();
    return () => {
      cancelled = true;
    };
  }, [sessionId]);

  useEffect(() => {
    const latest = events.length > 0 ? events[events.length - 1] : undefined;
    if (!latest) {
      return;
    }
    setThreadMessages((prev) => mergeEventMessage(prev, latest));
  }, [events]);

  const onNew = useCallback(
    async (message: AppendMessage) => {
      const text = extractUserText(message);
      if (!text) {
        return;
      }
      setThreadMessages((prev) => [...prev, toTextMessage('user', text)]);
      await actions.execute(text, DEFAULT_MODEL, sessionId);
    },
    [actions, sessionId],
  );

  const runtime = useExternalStoreRuntime<ThreadMessageLike>({
    messages: threadMessages,
    onNew,
    onCancel: async () => {
      actions.disconnect();
    },
    convertMessage: (message) => message,
  });

  const toolStates = useMemo(
    () =>
      events
        .filter((event) => event.type === 'progress')
        .map((event) => {
          const eventRecord = event as unknown as Record<string, unknown>;
          const state =
            typeof eventRecord.tool_state === 'object' && eventRecord.tool_state !== null
              ? (eventRecord.tool_state as Record<string, unknown>)
              : {};
          return {
            seq: typeof eventRecord.seq === 'number' ? eventRecord.seq : -1,
            tool_name: String(state.tool_name ?? 'runtime_step'),
            status: String(state.status ?? 'running'),
            input_summary: String(state.input_summary ?? ''),
          };
        }),
    [events],
  );

  return {
    runtime,
    taskId,
    status,
    events,
    isConnected,
    queuePosition,
    isQueued: status?.status === 'queued',
    sessionId,
    toolStates,
    retry: actions.retry,
    cancel: actions.cancel,
    refresh: actions.refresh,
    resume: actions.resume,
  };
}
