import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { cancelTask, executeTask, getTaskStatus, retryTask, type TaskStatusResponse } from '../features/agent/api';
import { connectAgentWs, type AgentWsEvent } from '../features/agent/ws';

export function useAgentRuntime() {
  const [taskId, setTaskId] = useState<string | null>(null);
  const [events, setEvents] = useState<AgentWsEvent[]>([]);
  const [status, setStatus] = useState<TaskStatusResponse | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [queuePosition, setQueuePosition] = useState<number | null>(null);
  const wsClientRef = useRef<{ close: () => void; reconnect: (lastEventSeq?: number) => void } | null>(null);
  const lastSeqRef = useRef(0);
  const seenSeqRef = useRef<Set<number>>(new Set());

  const appendEvent = (event: AgentWsEvent) => {
    const seqValue = (event as { seq?: unknown }).seq;
    if (typeof seqValue === 'number' && seqValue >= 0) {
      if (seenSeqRef.current.has(seqValue)) {
        return;
      }
      seenSeqRef.current.add(seqValue);
    }

    setEvents((prev) => [...prev, event]);
    if (typeof (event as { seq?: unknown }).seq === 'number') {
      lastSeqRef.current = Math.max(lastSeqRef.current, (event as { seq: number }).seq);
    }
    if (event.type === 'resume_ack' && 'to_seq' in event) {
      lastSeqRef.current = Math.max(lastSeqRef.current, Number(event.to_seq) || 0);
    }
  };

  const reconnectWs = (nextTaskId: string, lastEventSeq?: number) => {
    wsClientRef.current?.close();
    wsClientRef.current = connectAgentWs(nextTaskId, appendEvent, {
      lastEventSeq,
      onOpen: () => setIsConnected(true),
      onClose: () => setIsConnected(false),
    });
  };

  const resetRuntime = useCallback(() => {
    wsClientRef.current?.close();
    wsClientRef.current = null;
    setTaskId(null);
    setEvents([]);
    setStatus(null);
    setIsConnected(false);
    setQueuePosition(null);
    lastSeqRef.current = 0;
    seenSeqRef.current = new Set();
  }, []);

  useEffect(() => {
    return () => {
      wsClientRef.current?.close();
      wsClientRef.current = null;
    };
  }, []);

  const actions = useMemo(
    () => ({
      async execute(inputPrompt: string, modelProfile: string, sessionId?: string) {
        const result = await executeTask({
          input_prompt: inputPrompt,
          model_profile: modelProfile,
          context: sessionId ? { session_id: sessionId } : undefined,
        });
        setTaskId(result.task_id);
        setStatus(null);
        setQueuePosition(typeof result.queue_position === 'number' ? result.queue_position : null);
        setEvents([]);
        lastSeqRef.current = 0;
        seenSeqRef.current = new Set();
        reconnectWs(result.task_id, 0);
        return { ...result, close: () => wsClientRef.current?.close() };
      },
      async refresh() {
        if (!taskId) {
          return null;
        }
        const latest = await getTaskStatus(taskId);
        setStatus(latest);
        if (latest.status !== 'queued') {
          setQueuePosition(null);
        }
        return latest;
      },
      async retry() {
        if (!taskId) {
          return null;
        }
        const latest = await retryTask(taskId);
        setStatus(latest);
        return latest;
      },
      async cancel() {
        if (!taskId) {
          return null;
        }
        const latest = await cancelTask(taskId);
        setStatus(latest);
        return latest;
      },
      resume() {
        if (!taskId) {
          return;
        }
        if (wsClientRef.current) {
          const reconnect = (wsClientRef.current as { reconnect?: (lastEventSeq?: number) => void }).reconnect;
          if (typeof reconnect === 'function') {
            reconnect(lastSeqRef.current);
            return;
          }
        }
        reconnectWs(taskId, lastSeqRef.current);
      },
      disconnect() {
        wsClientRef.current?.close();
      },
    }),
    [taskId],
  );

  return {
    taskId,
    status,
    events,
    isConnected,
    queuePosition,
    actions,
    resetRuntime,
  };
}
