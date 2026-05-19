import { getRuntimeAuthHeaders } from "./runtimeConfig";

export type Citation = {
  citation_id: string;
  run_id?: string;
  source_type: string;
  source_ref: string;
  snippet: string;
  confidence: number;
};

export type RunStatusPayload = {
  run_id: string;
  status: string;
  current_step_seq: number;
  retry_count: number;
  trace_id: string;
  final_answer: string | null;
  citations: Citation[];
};

export type RetryMode = "same_input" | "rewrite_input";

export type RetryRunResponse = {
  run_id: string;
  status: string;
  retry_count: number;
  trace_id: string;
};

export type CancelRunResponse = {
  run_id: string;
  status: string;
  retry_count: number;
  trace_id: string;
};

export type CreateSessionResponse = {
  thread_id: string;
  status: string;
  created_at: string;
};

export type ThreadSummary = {
  thread_id: string;
  status: string;
  title: string;
  last_message: string;
  message_count: number;
  created_at: string;
  updated_at: string;
};

export type ListSessionsResponse = {
  sessions: ThreadSummary[];
};

export type CreateRunResponse = {
  run_id: string;
  status: string;
  trace_id: string;
};

export type ThreadMessagePayload = {
  message_id: string;
  thread_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  version: number;
  edited_from_message_id: string | null;
  origin_message_id: string | null;
  created_at: string;
};

export type EditMessageResponse = {
  run_id: string;
  status: string;
  trace_id: string;
  message: ThreadMessagePayload;
};

export type ListMessagesResponse = {
  thread_id: string;
  items: ThreadMessagePayload[];
};

export interface RuntimeClient {
  createSession(title?: string): Promise<CreateSessionResponse>;
  listSessions(limit?: number): Promise<ListSessionsResponse>;
  deleteSession(threadId: string): Promise<void>;
  createRun(threadId: string, message: string, idempotencyKey: string): Promise<CreateRunResponse>;
  getRunStatus(threadId: string, runId: string): Promise<RunStatusPayload>;
  listMessages(threadId: string): Promise<ListMessagesResponse>;
  editMessage(threadId: string, messageId: string, content: string): Promise<EditMessageResponse>;
  editAndRerun(threadId: string, messageId: string, content: string): Promise<RunStatusPayload>;
  retryRun(threadId: string, runId: string, mode: RetryMode, message?: string): Promise<RunStatusPayload>;
  cancelRun(threadId: string, runId: string): Promise<RunStatusPayload>;
  submitTurn(threadId: string, message: string): Promise<RunStatusPayload>;
}

class HttpRuntimeClient implements RuntimeClient {
  constructor(private readonly baseUrl: string = "/api/v1/chat") {}

  async createSession(title = ""): Promise<CreateSessionResponse> {
    return this.request<CreateSessionResponse>("/sessions", {
      method: "POST",
      body: JSON.stringify({ title }),
    });
  }

  async listSessions(limit = 50): Promise<ListSessionsResponse> {
    return this.request<ListSessionsResponse>(`/sessions?limit=${limit}`, {
      method: "GET",
    });
  }

  async deleteSession(threadId: string): Promise<void> {
    await this.request<void>(`/sessions/${threadId}`, {
      method: "DELETE",
    });
  }

  async createRun(threadId: string, message: string, idempotencyKey: string): Promise<CreateRunResponse> {
    return this.request<CreateRunResponse>(`/sessions/${threadId}/runs`, {
      method: "POST",
      body: JSON.stringify({ message, idempotency_key: idempotencyKey }),
    });
  }

  async getRunStatus(threadId: string, runId: string): Promise<RunStatusPayload> {
    return this.request<RunStatusPayload>(`/sessions/${threadId}/runs/${runId}`, {
      method: "GET",
    });
  }

  async listMessages(threadId: string): Promise<ListMessagesResponse> {
    return this.request<ListMessagesResponse>(`/sessions/${threadId}/messages`, {
      method: 'GET',
    });
  }

  async editMessage(threadId: string, messageId: string, content: string): Promise<EditMessageResponse> {
    const idempotencyKey = `idem_edit_${Date.now()}_${Math.random().toString(16).slice(2, 10)}`;
    return this.request<EditMessageResponse>(`/sessions/${threadId}/messages/${messageId}`, {
      method: 'PUT',
      body: JSON.stringify({ content, idempotency_key: idempotencyKey }),
    });
  }

  async editAndRerun(threadId: string, messageId: string, content: string): Promise<RunStatusPayload> {
    const edited = await this.editMessage(threadId, messageId, content);
    return this.pollUntilTerminal(threadId, edited.run_id);
  }

  async retryRun(threadId: string, runId: string, mode: RetryMode, message?: string): Promise<RunStatusPayload> {
    const idempotencyKey = `idem_retry_${Date.now()}_${Math.random().toString(16).slice(2, 10)}`;
    const body: Record<string, string> = {
      mode,
      idempotency_key: idempotencyKey,
    };
    if (typeof message === "string" && message.trim()) {
      body.message = message.trim();
    }

    const retried = await this.request<RetryRunResponse>(`/sessions/${threadId}/runs/${runId}/retry`, {
      method: "POST",
      body: JSON.stringify(body),
    });

    const terminal = new Set(["completed", "failed", "failed_retryable", "failed_terminal", "cancelled"]);
    if (terminal.has(retried.status)) {
      return this.getRunStatus(threadId, runId);
    }
    return this.pollUntilTerminal(threadId, runId);
  }

  async cancelRun(threadId: string, runId: string): Promise<RunStatusPayload> {
    await this.request<CancelRunResponse>(`/sessions/${threadId}/runs/${runId}/cancel`, {
      method: "POST",
    });
    return this.getRunStatus(threadId, runId);
  }

  async submitTurn(threadId: string, message: string): Promise<RunStatusPayload> {
    const idempotencyKey = `idem_${Date.now()}_${Math.random().toString(16).slice(2, 10)}`;
    const run = await this.createRun(threadId, message, idempotencyKey);

    return this.pollUntilTerminal(threadId, run.run_id);
  }

  private async pollUntilTerminal(threadId: string, runId: string): Promise<RunStatusPayload> {
    let latest = await this.getRunStatus(threadId, runId);

    const terminal = new Set(["completed", "failed", "failed_retryable", "failed_terminal", "cancelled"]);
    if (terminal.has(latest.status)) {
      return latest;
    }

    for (let i = 0; i < 20; i += 1) {
      await new Promise((resolve) => setTimeout(resolve, 50));
      latest = await this.getRunStatus(threadId, runId);
      if (terminal.has(latest.status)) {
        return latest;
      }
    }

    return latest;
  }

  private async request<T>(path: string, init: RequestInit): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...getRuntimeAuthHeaders("user"),
        ...(init.headers ?? {}),
      },
    });

    if (!response.ok) {
      let message = `runtime request failed: ${response.status}`;
      try {
        const payload = (await response.json()) as {
          detail?: { code?: string; message?: string } | string;
        };
        const detail = payload.detail;
        if (typeof detail === "string" && detail.trim()) {
          message = detail;
        } else if (detail && typeof detail === "object") {
          const code = typeof detail.code === "string" ? detail.code : "";
          const detailMessage = typeof detail.message === "string" ? detail.message : "";
          if (code === "RETRY_IN_PROGRESS") {
            message = "任务正在重试中，请稍后刷新";
          } else if (detailMessage) {
            message = detailMessage;
          }
        }
      } catch {
        // Ignore JSON parse errors and keep fallback message.
      }
      throw new Error(message);
    }
    if (response.status === 204) {
      return undefined as T;
    }
    return (await response.json()) as T;
  }
}

export const runtimeClient: RuntimeClient = new HttpRuntimeClient();
