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

type ThreadConversation = {
  thread_id: string;
  messages: ChatMessage[];
  runs: Record<string, ConversationRunState>;
};

type ConversationStoreState = {
  threads: Record<string, ThreadConversation>;
  ensureThread: (threadId: string) => void;
  appendMessage: (threadId: string, message: ChatMessage) => void;
  addUserMessage: (threadId: string, content: string, runId?: string) => ChatMessage;
  addAssistantMessage: (threadId: string, content: string, runId?: string) => ChatMessage;
  upsertRun: (threadId: string, run: ConversationRunState) => void;
  reset: () => void;
};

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
        },
      },
    }));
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

  reset: () => {
    set({ threads: {} });
  },
}));
