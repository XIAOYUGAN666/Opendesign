import { useCallback, useEffect, useRef, useState } from 'react';
import { ChatMessage, useChatStore } from '../store/chatStore';

const HTTP_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000';
const WS_BASE = import.meta.env.VITE_WS_BASE_URL ?? 'ws://127.0.0.1:8000';

const WS_PATHS = ['/ws/chat', '/api/ws/chat'];

interface SessionResponse {
  id: string;
  title: string;
}

function toLocalMessage(message: {
  id?: string;
  role: ChatMessage['role'];
  content: string;
  created_at?: string;
}): ChatMessage {
  return {
    id: message.id ?? crypto.randomUUID(),
    role: message.role,
    content: message.content,
    createdAt: message.created_at,
  };
}

export function useChat() {
  const {
    sessionId,
    messages,
    steps,
    connectionStatus,
    error,
    setSessionId,
    setMessages,
    addMessage,
    addStep,
    setSteps,
    setConnectionStatus,
    setError,
  } = useChatStore();

  const wsRef = useRef<WebSocket | null>(null);
  const [isReady, setIsReady] = useState(false);

  const ensureSession = useCallback(async (): Promise<string> => {
    if (sessionId) {
      return sessionId;
    }

    const response = await fetch(`${HTTP_BASE}/api/sessions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });

    if (!response.ok) {
      throw new Error(`创建会话失败: ${response.status}`);
    }

    const data = (await response.json()) as SessionResponse;
    setSessionId(data.id);
    return data.id;
  }, [sessionId, setSessionId]);

  const loadHistory = useCallback(
    async (targetSessionId: string) => {
      const response = await fetch(`${HTTP_BASE}/api/sessions/${targetSessionId}/messages`);
      if (!response.ok) {
        throw new Error(`加载历史消息失败: ${response.status}`);
      }

      const data = (await response.json()) as Array<{
        id: string;
        role: ChatMessage['role'];
        content: string;
        created_at?: string;
      }>;

      setMessages(data.map(toLocalMessage));
      setSteps([]);
    },
    [setMessages, setSteps],
  );

  const connect = useCallback(async () => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      return;
    }

    setConnectionStatus('connecting');
    setError(null);

    try {
      const id = await ensureSession();
      await loadHistory(id);

      let lastError: Error | null = null;

      for (const path of WS_PATHS) {
        const url = `${WS_BASE}${path}/${id}`;

        try {
          await new Promise<void>((resolve, reject) => {
            const socket = new WebSocket(url);
            wsRef.current = socket;

            socket.onopen = () => {
              setConnectionStatus('connected');
              setIsReady(true);
              resolve();
            };

            socket.onmessage = (event) => {
              const payload = JSON.parse(event.data) as {
                type?: 'step' | 'message';
                role?: ChatMessage['role'];
                content?: string;
                step?: string;
                steps?: string[];
              };

              if (payload.type === 'step' && payload.step) {
                addStep(payload.step);
                return;
              }

              if (Array.isArray(payload.steps) && payload.steps.length > 0) {
                payload.steps.forEach((item) => addStep(item));
                return;
              }

              if (!payload.content) {
                return;
              }

              if ((payload.role ?? 'assistant') === 'assistant') {
                addStep('已收到后端回复');
              }

              addMessage({
                id: crypto.randomUUID(),
                role: payload.role ?? 'assistant',
                content: payload.content,
              });
            };

            socket.onerror = () => {
              reject(new Error(`WebSocket 连接失败: ${url}`));
            };

            socket.onclose = () => {
              wsRef.current = null;
              setIsReady(false);
              setConnectionStatus('idle');
            };
          });

          return;
        } catch (err) {
          lastError = err instanceof Error ? err : new Error(String(err));
        }
      }

      throw lastError ?? new Error('WebSocket 握手失败');
    } catch (err) {
      const message = err instanceof Error ? err.message : '连接失败';
      setConnectionStatus('error');
      setError(message);
      setIsReady(false);
    }
  }, [
    addMessage,
    ensureSession,
    loadHistory,
    setConnectionStatus,
    setError,
  ]);

  const disconnect = useCallback(() => {
    wsRef.current?.close();
    wsRef.current = null;
    setIsReady(false);
    setConnectionStatus('idle');
  }, [setConnectionStatus]);

  const abortGeneration = useCallback(() => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      return;
    }

    wsRef.current.send(JSON.stringify({ type: 'abort' }));
    addStep('已发送中止请求');
  }, [addStep]);

  const sendMessage = useCallback(
    (content: string) => {
      const trimmed = content.trim();
      if (!trimmed || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
        return;
      }

      addMessage({
        id: crypto.randomUUID(),
        role: 'user',
        content: trimmed,
      });

      wsRef.current.send(JSON.stringify({ content: trimmed }));
    },
    [addMessage],
  );

  useEffect(() => {
    void connect();
    return () => {
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, [connect]);

  return {
    sessionId,
    messages,
    steps,
    connectionStatus,
    error,
    isReady,
    connect,
    disconnect,
    abortGeneration,
    sendMessage,
  };
}
