export type RuntimeEventEnvelope = {
  event_seq: number;
  event_type: string;
  thread_id: string;
  run_id: string;
  trace_id: string;
  timestamp: string;
  payload: Record<string, unknown>;
};

type SubscribeOptions = {
  threadId: string;
  runId?: string;
  lastEventSeq?: number;
  token?: string;
  tenantId?: string;
  clientId?: string;
  userId?: string;
  onEvent: (event: RuntimeEventEnvelope) => void;
  onResumeAck?: (event: RuntimeEventEnvelope) => void;
  onOpen?: () => void;
  onError?: (error: Event) => void;
  onStateChange?: (state: 'connecting' | 'connected' | 'reconnecting' | 'closed') => void;
};

export class ChatWsClient {
  constructor(private readonly basePath: string = '/ws/v1/chat') {}

  private resolveUrl(path: string): string {
    if (path.startsWith('ws://') || path.startsWith('wss://')) {
      return path;
    }
    const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
    if (path.startsWith('/')) {
      return `${protocol}://${window.location.host}${path}`;
    }
    return `${protocol}://${window.location.host}/${path}`;
  }

  subscribe(options: SubscribeOptions): () => void {
    let stopped = false;
    let socket: WebSocket | null = null;
    let reconnectDelay = 250;
    let latestSeq = options.lastEventSeq ?? 0;

    const connect = () => {
      if (stopped) {
        return;
      }
      options.onStateChange?.('connecting');

      const params = new URLSearchParams({
        last_event_seq: String(latestSeq),
      });
      if (options.runId) {
        params.set('run_id', options.runId);
      }
      if (options.token) {
        params.set('token', options.token);
      }
      if (options.tenantId) {
        params.set('tenant_id', options.tenantId);
      }
      if (options.clientId) {
        params.set('client_id', options.clientId);
      }
      if (options.userId) {
        params.set('user_id', options.userId);
      }

      const url = this.resolveUrl(`${this.basePath}/threads/${encodeURIComponent(options.threadId)}?${params.toString()}`);
      socket = new WebSocket(url);

      socket.onopen = () => {
        reconnectDelay = 250;
        options.onStateChange?.('connected');
        options.onOpen?.();
      };

      socket.onmessage = (msg) => {
        try {
          const event = JSON.parse(msg.data as string) as RuntimeEventEnvelope;
          if (event.event_type === 'resume_ack') {
            if (typeof event.event_seq === 'number') {
              latestSeq = Math.max(latestSeq, event.event_seq);
            }
            options.onResumeAck?.(event);
            return;
          }
          if (typeof event.event_seq !== 'number') {
            return;
          }
          if (event.event_seq <= latestSeq) {
            return;
          }
          latestSeq = event.event_seq;
          options.onEvent(event);
        } catch {
          // ignore invalid payload
        }
      };

      socket.onerror = (event) => {
        options.onError?.(event);
      };

      socket.onclose = () => {
        if (stopped) {
          options.onStateChange?.('closed');
          return;
        }
        options.onStateChange?.('reconnecting');
        const nextDelay = reconnectDelay;
        reconnectDelay = Math.min(4000, reconnectDelay * 2);
        window.setTimeout(connect, nextDelay);
      };
    };

    connect();

    return () => {
      stopped = true;
      socket?.close();
    };
  }
}

export const chatWsClient = new ChatWsClient();
