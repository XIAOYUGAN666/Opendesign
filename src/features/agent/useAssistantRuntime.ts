import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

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

function extractTextFromThreadMessage(message: ThreadMessageLike): string {
  const content = Array.isArray((message as { content?: unknown }).content)
    ? ((message as { content: ReadonlyArray<Record<string, unknown>> }).content)
    : [];
  return content
    .filter((part) => part.type === 'text' && typeof part.text === 'string')
    .map((part) => String(part.text))
    .join('')
    .trim();
}

function findLatestUserMessage(messages: ThreadMessageLike[]): { index: number; text: string } | null {
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    if (messages[i].role !== 'user') {
      continue;
    }
    const text = extractTextFromThreadMessage(messages[i]);
    if (text) {
      return { index: i, text };
    }
  }
  return null;
}

type ToolCallPart = {
  type: 'tool-call';
  toolCallId: string;
  toolName: string;
  args: Record<string, unknown>;
  result: string;
};

type RuntimeMessageMeta = {
  runtime_kind?: 'tool_execution';
  run_id?: string;
};

type RuntimeMessageLike = ThreadMessageLike & {
  content?: Array<Record<string, unknown>>;
  metadata?: RuntimeMessageMeta;
};

function isToolExecutionMessage(message: ThreadMessageLike, runId?: string): boolean {
  const candidate = message as RuntimeMessageLike;
  if (candidate.role !== 'assistant') {
    return false;
  }
  const kind = candidate.metadata?.runtime_kind;
  if (kind !== 'tool_execution') {
    return false;
  }
  if (!runId) {
    return true;
  }
  return candidate.metadata?.run_id === runId;
}

function finalizeToolExecutionMessages(
  prev: ThreadMessageLike[],
  runId: string | null,
  result: 'completed' | 'failed' | 'cancelled',
): ThreadMessageLike[] {
  return prev.map((message) => {
    if (!isToolExecutionMessage(message, runId ?? undefined)) {
      return message;
    }

    const candidate = message as RuntimeMessageLike;
    const nextParts = (candidate.content ?? []).map((part) => {
      if (part.type !== 'tool-call') {
        return part;
      }
      const currentResult = String(part.result ?? 'running');
      if (currentResult !== 'running') {
        return part;
      }
      return {
        ...part,
        result,
      };
    });

    return {
      ...candidate,
      content: nextParts,
    } as unknown as ThreadMessageLike;
  });
}

function findLatestToolExecutionMessageIndex(prev: ThreadMessageLike[], runId: string | null): number {
  for (let i = prev.length - 1; i >= 0; i -= 1) {
    if (isToolExecutionMessage(prev[i], runId ?? undefined)) {
      return i;
    }
  }
  return -1;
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
    const stepType = toolState !== null ? String(toolState.step_type ?? '') : '';
    const progressMessage = typeof eventRecord.message === 'string' ? eventRecord.message : '正在执行任务...';
    const runId = typeof eventRecord.run_id === 'string' ? eventRecord.run_id : null;

    const toolPart: ToolCallPart = {
      type: 'tool-call',
      toolCallId: `tool_${runId ?? 'runtime'}_${event.seq ?? Date.now()}`,
      toolName,
      args: {
        input_summary: inputSummary,
        step_type: stepType,
      },
      result: 'running',
    };

    const targetIndex = findLatestToolExecutionMessageIndex(prev, runId);
    if (targetIndex >= 0) {
      const nextMessages = [...prev];
      const target = nextMessages[targetIndex] as RuntimeMessageLike;
      const currentParts: Array<Record<string, unknown>> = [
        ...((target.content ?? []) as Array<Record<string, unknown>>),
      ];
      const textPartIndex = currentParts.findIndex((part) => part.type === 'text');
      if (textPartIndex >= 0) {
        currentParts[textPartIndex] = { type: 'text', text: progressMessage };
      } else {
        currentParts.unshift({ type: 'text', text: progressMessage });
      }

      const exists = currentParts.some(
        (part) => part.type === 'tool-call' && part.toolCallId === toolPart.toolCallId,
      );
      if (!exists) {
        currentParts.push(toolPart as unknown as Record<string, unknown>);
      }

      nextMessages[targetIndex] = {
        ...target,
        content: currentParts,
      } as unknown as ThreadMessageLike;
      return nextMessages;
    }

    return [
      ...prev,
      {
        role: 'assistant',
        metadata: {
          runtime_kind: 'tool_execution',
          run_id: runId ?? undefined,
        },
        content: [
          { type: 'text', text: progressMessage },
          toolPart,
        ],
      } as ThreadMessageLike,
    ];
  }

  if (event.type === 'result') {
    const eventRecord = event as unknown as Record<string, unknown>;
    const output = typeof eventRecord.output === 'string' ? eventRecord.output : '任务完成';
    const runId = typeof eventRecord.run_id === 'string' ? eventRecord.run_id : null;
    const normalized = finalizeToolExecutionMessages(prev, runId, 'completed');
    return [...normalized, toTextMessage('assistant', output)];
  }

  if (event.type === 'error') {
    const eventRecord = event as unknown as Record<string, unknown>;
    const message = typeof eventRecord.message === 'string' ? eventRecord.message : String(eventRecord.code ?? 'UNKNOWN');
    const runId = typeof eventRecord.run_id === 'string' ? eventRecord.run_id : null;
    const normalized = finalizeToolExecutionMessages(prev, runId, 'failed');
    return [...normalized, toTextMessage('assistant', `执行失败: ${message}`)];
  }

  if (event.type === 'cancel_ack') {
    const eventRecord = event as unknown as Record<string, unknown>;
    const message = typeof eventRecord.message === 'string' ? eventRecord.message : '任务已取消';
    const runId = typeof eventRecord.run_id === 'string' ? eventRecord.run_id : null;
    const normalized = finalizeToolExecutionMessages(prev, runId, 'cancelled');
    return [...normalized, toTextMessage('assistant', message)];
  }

  return prev;
}

export interface AssistantRuntimeOptions {
  sessionId?: string;
}

export function useAssistantRuntime(options?: AssistantRuntimeOptions) {
  const { taskId, status, events, isConnected, queuePosition, actions, resetRuntime } = useAgentRuntime();
  const [fallbackSessionId] = useState<string>(() => {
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
  const sessionId = (options?.sessionId ?? '').trim() || fallbackSessionId;
  const [threadMessages, setThreadMessages] = useState<ThreadMessageLike[]>([]);
  const processedEventCountRef = useRef(0);
  const isRunning = useMemo(() => {
    if (!taskId) {
      return false;
    }
    const hasTerminalEvent = events.some((event) =>
      event.type === 'result' || event.type === 'error' || event.type === 'cancel_ack',
    );
    return !hasTerminalEvent;
  }, [events, taskId]);

  useEffect(() => {
    resetRuntime();
    processedEventCountRef.current = 0;
    setThreadMessages([]);
  }, [resetRuntime, sessionId]);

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
        setThreadMessages((prev) => (prev.length > 0 ? prev : restored));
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
    if (events.length === 0) {
      processedEventCountRef.current = 0;
      return;
    }

    if (processedEventCountRef.current > events.length) {
      processedEventCountRef.current = 0;
    }

    const pendingEvents = events.slice(processedEventCountRef.current);
    if (pendingEvents.length === 0) {
      return;
    }

    setThreadMessages((prev) => pendingEvents.reduce((next, event) => mergeEventMessage(next, event), prev));
    processedEventCountRef.current = events.length;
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

  const onReload = useCallback(async () => {
    if (isRunning) {
      return;
    }

    const latestUser = findLatestUserMessage(threadMessages);
    if (!latestUser) {
      return;
    }

    setThreadMessages((prev) => prev.slice(0, latestUser.index + 1));
    await actions.execute(latestUser.text, DEFAULT_MODEL, sessionId);
  }, [actions, isRunning, sessionId, threadMessages]);

  const runtime = useExternalStoreRuntime<ThreadMessageLike>({
    messages: threadMessages,
    isRunning,
    onNew,
    onReload,
    onCancel: async () => {
      await actions.cancel();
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
    isRunning,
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
