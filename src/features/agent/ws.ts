import type { AgentRuntimeEvent } from './runtimeTypes';

export type AgentWsEvent = AgentRuntimeEvent;

const AGENT_TENANT_ID = import.meta.env.VITE_AGENT_TENANT_ID ?? 'opendesign-prod';
const AGENT_CLIENT_ID = import.meta.env.VITE_AGENT_CLIENT_ID ?? 'web-console';
const AGENT_USER_ID = import.meta.env.VITE_AGENT_USER_ID ?? 'local-user';
const AGENT_API_KEY = import.meta.env.VITE_AGENT_API_KEY ?? 'dev-local-key';

export interface ConnectAgentWsOptions {
  lastEventSeq?: number;
  onOpen?: () => void;
  onClose?: () => void;
  reconnectAttempts?: number;
  reconnectDelayMs?: number;
}

export interface AgentWsClient {
  close: () => void;
  reconnect: (lastEventSeq?: number) => void;
}

export function buildAgentWsUrl(taskId: string, lastEventSeq?: number): string {
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
  const host = window.location.host || 'localhost:8000';
  const url = new URL(`${protocol}://${host}/ws/agent/${taskId}`);
  url.searchParams.set('token', AGENT_API_KEY);
  url.searchParams.set('tenant_id', AGENT_TENANT_ID);
  url.searchParams.set('client_id', AGENT_CLIENT_ID);
  url.searchParams.set('user_id', AGENT_USER_ID);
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
  const maxReconnectAttempts = options?.reconnectAttempts ?? 3;
  const reconnectDelayMs = options?.reconnectDelayMs ?? 1000;
  let reconnectCount = 0;
  let manuallyClosed = false;
  let latestSeq = options?.lastEventSeq ?? 0;
  let ws: WebSocket | null = null;

  const openSocket = (resumeSeq: number) => {
    ws = new WebSocket(buildAgentWsUrl(taskId, resumeSeq));

    ws.onopen = () => {
      reconnectCount = 0;
      options?.onOpen?.();
    };

    ws.onclose = () => {
      options?.onClose?.();
      if (manuallyClosed) {
        return;
      }
      if (reconnectCount >= maxReconnectAttempts) {
        return;
      }
      reconnectCount += 1;
      window.setTimeout(() => {
        openSocket(latestSeq);
      }, reconnectDelayMs);
    };

    ws.onmessage = (message) => {
      try {
        const data = JSON.parse(message.data) as AgentWsEvent;
        if (typeof (data as { seq?: unknown }).seq === 'number') {
          latestSeq = Math.max(latestSeq, Number((data as { seq: number }).seq));
        }
        if (data.type === 'resume_ack' && 'to_seq' in data && typeof data.to_seq === 'number') {
          latestSeq = Math.max(latestSeq, data.to_seq);
        }
        onEvent(data);
      } catch {
        onEvent({ type: 'error', task_id: taskId, seq: -1, code: 'BAD_EVENT', message: '事件解析失败' });
      }
    };
  };

  openSocket(latestSeq);

  return {
    close: () => {
      manuallyClosed = true;
      ws?.close();
    },
    reconnect: (lastEventSeq?: number) => {
      manuallyClosed = true;
      ws?.close();
      manuallyClosed = false;
      reconnectCount = 0;
      latestSeq = typeof lastEventSeq === 'number' ? lastEventSeq : latestSeq;
      openSocket(latestSeq);
    },
  };
}
