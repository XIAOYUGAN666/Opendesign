export type AgentWsEvent =
  | { type: 'progress'; task_id: string; seq: number; status: string; message?: string }
  | { type: 'result'; task_id: string; seq: number; status: string; output: string }
  | { type: 'error'; task_id: string; seq: number; code: string; message: string }
  | { type: 'heartbeat'; task_id: string; seq: number; ts: string }
  | { type: 'resume_ack'; task_id: string; from_seq: number; to_seq: number }
  | { type: string; [key: string]: unknown };

export interface ConnectAgentWsOptions {
  lastEventSeq?: number;
  onOpen?: () => void;
  onClose?: () => void;
}

export interface AgentWsClient {
  close: () => void;
}

export function buildAgentWsUrl(taskId: string, lastEventSeq?: number): string {
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
  const host = window.location.host || 'localhost:8000';
  const url = new URL(`${protocol}://${host}/ws/agent/${taskId}`);
  if (typeof lastEventSeq === 'number' && Number.isFinite(lastEventSeq) && lastEventSeq >= 0) {
    url.searchParams.set('last_event_seq', String(lastEventSeq));
  }
  return url.toString();
}

export function connectAgentWs(
  taskId: string,
  onEvent: (event: AgentWsEvent) => void,
  options?: ConnectAgentWsOptions,
): AgentWsClient {
  const ws = new WebSocket(buildAgentWsUrl(taskId, options?.lastEventSeq));

  ws.onopen = () => {
    options?.onOpen?.();
  };

  ws.onclose = () => {
    options?.onClose?.();
  };

  ws.onmessage = (message) => {
    try {
      const data = JSON.parse(message.data) as AgentWsEvent;
      onEvent(data);
    } catch {
      onEvent({ type: 'error', task_id: taskId, seq: -1, code: 'BAD_EVENT', message: '事件解析失败' });
    }
  };

  return {
    close: () => ws.close(),
  };
}
