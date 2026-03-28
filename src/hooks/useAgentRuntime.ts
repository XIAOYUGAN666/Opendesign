import { useEffect, useMemo, useRef, useState } from 'react';

import { executeTask, getTaskStatus, retryTask, type TaskStatusResponse } from '../features/agent/api';
import { connectAgentWs, type AgentWsEvent } from '../features/agent/ws';

export function useAgentRuntime() {
  const [taskId, setTaskId] = useState<string | null>(null);
  const [events, setEvents] = useState<AgentWsEvent[]>([]);
  const [status, setStatus] = useState<TaskStatusResponse | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const wsClientRef = useRef<{ close: () => void } | null>(null);
  const lastSeqRef = useRef(0);

  const appendEvent = (event: AgentWsEvent) => {
    setEvents((prev) => [...prev, event]);
    if (typeof (event as { seq?: unknown }).seq === 'number') {
      lastSeqRef.current = Math.max(lastSeqRef.current, (event as { seq: number }).seq);
    }
    if (event.type === 'resume_ack') {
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

  useEffect(() => {
    return () => {
      wsClientRef.current?.close();
      wsClientRef.current = null;
    };
  }, []);

  const actions = useMemo(
    () => ({
      async execute(inputPrompt: string, modelProfile: string) {
        const result = await executeTask({ input_prompt: inputPrompt, model_profile: modelProfile });
        setTaskId(result.task_id);
        setStatus(null);
        setEvents([]);
        lastSeqRef.current = 0;
        reconnectWs(result.task_id, 0);
        return { ...result, close: () => wsClientRef.current?.close() };
      },
      async refresh() {
        if (!taskId) {
          return null;
        }
        const latest = await getTaskStatus(taskId);
        setStatus(latest);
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
      resume() {
        if (!taskId) {
          return;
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
    actions,
  };
}
