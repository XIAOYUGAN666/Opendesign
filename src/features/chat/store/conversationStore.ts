import { create } from "zustand";

export type ChatRole = "user" | "assistant" | "system";

export type ChatMessage = {
  message_id: string;
  thread_id: string;
  role: ChatRole;
  content: string;
  created_at: string;
  run_id?: string;
};

export type ConversationRunState = {
  run_id: string;
  status: string;
  current_step_seq: number;
  retry_count: number;
  trace_id: string;
  final_answer: string | null;
};

export type RuntimeTimelineEvent = {
  event_seq: number;
  event_type: string;
  thread_id: string;
  run_id: string;
  trace_id: string;
  timestamp: string;
  payload: Record<string, unknown>;
};

export type WsConnectionState = 'idle' | 'connecting' | 'connected' | 'reconnecting' | 'error';

export type ThreadWsState = {
  connection: WsConnectionState;
  recovered: boolean;
  last_event_seq: number;
  terminal_run_ids: Record<string, true>;
};

type ThreadConversation = {
  thread_id: string;
  messages: ChatMessage[];
  runs: Record<string, ConversationRunState>;
  events: RuntimeTimelineEvent[];
  ws: ThreadWsState;
};

type ConversationStoreState = {
  threads: Record<string, ThreadConversation>;
  ensureThread: (threadId: string) => void;
  setThreadMessages: (threadId: string, messages: ChatMessage[]) => void;
  appendMessage: (threadId: string, message: ChatMessage) => void;
  addUserMessage: (threadId: string, content: string, runId?: string) => ChatMessage;
  addAssistantMessage: (threadId: string, content: string, runId?: string) => ChatMessage;
  upsertRun: (threadId: string, run: ConversationRunState) => void;
  appendRuntimeEvent: (threadId: string, event: RuntimeTimelineEvent) => void;
  setWsConnection: (threadId: string, connection: WsConnectionState) => void;
  setWsRecovered: (threadId: string, recovered: boolean) => void;
  markLastEventSeq: (threadId: string, eventSeq: number) => void;
  markTerminalRunSeen: (threadId: string, runId: string) => boolean;
  reset: () => void;
};

function buildInitialWsState(): ThreadWsState {
  return {
    connection: 'idle',
    recovered: false,
    last_event_seq: 0,
    terminal_run_ids: {},
  };
}

function nowIso(): string {
  return new Date().toISOString();
}

function buildMessage(
  threadId: string,
  role: ChatRole,
  content: string,
  runId?: string,
): ChatMessage {
  return {
    message_id: `msg_${Math.random().toString(16).slice(2, 10)}_${Date.now()}`,
    thread_id: threadId,
    role,
    content,
    created_at: nowIso(),
    run_id: runId,
  };
}

export const useConversationStore = create<ConversationStoreState>((set, get) => ({
  threads: {},

  ensureThread: (threadId) => {
    const current = get().threads[threadId];
    if (current) {
      return;
    }
    set((state) => ({
      threads: {
        ...state.threads,
        [threadId]: {
          thread_id: threadId,
          messages: [],
          runs: {},
          events: [],
          ws: buildInitialWsState(),
        },
      },
    }));
  },

  setThreadMessages: (threadId, messages) => {
    get().ensureThread(threadId);
    set((state) => {
      const thread = state.threads[threadId];
      return {
        threads: {
          ...state.threads,
          [threadId]: {
            ...thread,
            messages,
          },
        },
      };
    });
  },

  appendMessage: (threadId, message) => {
    get().ensureThread(threadId);
    set((state) => {
      const thread = state.threads[threadId];
      return {
        threads: {
          ...state.threads,
          [threadId]: {
            ...thread,
            messages: [...thread.messages, message],
          },
        },
      };
    });
  },

  addUserMessage: (threadId, content, runId) => {
    const message = buildMessage(threadId, "user", content, runId);
    get().appendMessage(threadId, message);
    return message;
  },

  addAssistantMessage: (threadId, content, runId) => {
    const message = buildMessage(threadId, "assistant", content, runId);
    get().appendMessage(threadId, message);
    return message;
  },

  upsertRun: (threadId, run) => {
    get().ensureThread(threadId);
    set((state) => {
      const thread = state.threads[threadId];
      return {
        threads: {
          ...state.threads,
          [threadId]: {
            ...thread,
            runs: {
              ...thread.runs,
              [run.run_id]: run,
            },
          },
        },
      };
    });
  },

  appendRuntimeEvent: (threadId, event) => {
    get().ensureThread(threadId);
    set((state) => {
      const thread = state.threads[threadId];
      const exists = thread.events.some(
        (item) => item.run_id === event.run_id && item.event_seq === event.event_seq,
      );
      if (exists) {
        return state;
      }
      return {
        threads: {
          ...state.threads,
          [threadId]: {
            ...thread,
            events: [...thread.events, event].slice(-100),
          },
        },
      };
    });
  },

  setWsConnection: (threadId, connection) => {
    get().ensureThread(threadId);
    set((state) => {
      const thread = state.threads[threadId];
      return {
        threads: {
          ...state.threads,
          [threadId]: {
            ...thread,
            ws: {
              ...thread.ws,
              connection,
            },
          },
        },
      };
    });
  },

  setWsRecovered: (threadId, recovered) => {
    get().ensureThread(threadId);
    set((state) => {
      const thread = state.threads[threadId];
      return {
        threads: {
          ...state.threads,
          [threadId]: {
            ...thread,
            ws: {
              ...thread.ws,
              recovered,
            },
          },
        },
      };
    });
  },

  markLastEventSeq: (threadId, eventSeq) => {
    get().ensureThread(threadId);
    set((state) => {
      const thread = state.threads[threadId];
      return {
        threads: {
          ...state.threads,
          [threadId]: {
            ...thread,
            ws: {
              ...thread.ws,
              last_event_seq: Math.max(thread.ws.last_event_seq, eventSeq),
            },
          },
        },
      };
    });
  },

  markTerminalRunSeen: (threadId, runId) => {
    get().ensureThread(threadId);
    const thread = get().threads[threadId];
    if (thread.ws.terminal_run_ids[runId]) {
      return false;
    }
    set((state) => {
      const current = state.threads[threadId];
      return {
        threads: {
          ...state.threads,
          [threadId]: {
            ...current,
            ws: {
              ...current.ws,
              terminal_run_ids: {
                ...current.ws.terminal_run_ids,
                [runId]: true,
              },
            },
          },
        },
      };
    });
    return true;
  },

  reset: () => {
    set({ threads: {} });
  },
}));
