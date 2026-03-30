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
  onEvent: (event: RuntimeEventEnvelope) => void;
  onOpen?: () => void;
  onError?: (error: Event) => void;
};

export class ChatWsClient {
  constructor(private readonly basePath: string = '/ws/v1/chat') {}

  subscribe(options: SubscribeOptions): () => void {
    let stopped = false;
    let socket: WebSocket | null = null;
    let reconnectDelay = 250;
    let latestSeq = options.lastEventSeq ?? 0;

    const connect = () => {
      if (stopped) {
        return;
      }

      const runQuery = options.runId ? `&run_id=${encodeURIComponent(options.runId)}` : '';
      const url = `${this.basePath}/threads/${encodeURIComponent(options.threadId)}?last_event_seq=${latestSeq}${runQuery}`;
      socket = new WebSocket(url);

      socket.onopen = () => {
        reconnectDelay = 250;
        options.onOpen?.();
      };

      socket.onmessage = (msg) => {
        try {
          const event = JSON.parse(msg.data as string) as RuntimeEventEnvelope;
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
          return;
        }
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
