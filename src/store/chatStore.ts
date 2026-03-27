import { create } from 'zustand';

export type ChatRole = 'user' | 'assistant' | 'system' | 'tool';

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  createdAt?: string;
}

export type ConnectionStatus = 'idle' | 'connecting' | 'connected' | 'error';

interface ChatState {
  sessionId: string | null;
  messages: ChatMessage[];
  steps: string[];
  connectionStatus: ConnectionStatus;
  error: string | null;
  setSessionId: (sessionId: string) => void;
  setMessages: (messages: ChatMessage[]) => void;
  addMessage: (message: ChatMessage) => void;
  setSteps: (steps: string[]) => void;
  addStep: (step: string) => void;
  setConnectionStatus: (status: ConnectionStatus) => void;
  setError: (error: string | null) => void;
  reset: () => void;
}

export const useChatStore = create<ChatState>((set) => ({
  sessionId: null,
  messages: [],
  steps: [],
  connectionStatus: 'idle',
  error: null,
  setSessionId: (sessionId) => set({ sessionId }),
  setMessages: (messages) => set({ messages }),
  addMessage: (message) =>
    set((state) => ({
      messages: [...state.messages, message],
    })),
  setSteps: (steps) => set({ steps }),
  addStep: (step) =>
    set((state) => ({
      steps: [...state.steps, step],
    })),
  setConnectionStatus: (connectionStatus) => set({ connectionStatus }),
  setError: (error) => set({ error }),
  reset: () =>
    set({
      sessionId: null,
      messages: [],
      steps: [],
      connectionStatus: 'idle',
      error: null,
    }),
}));
