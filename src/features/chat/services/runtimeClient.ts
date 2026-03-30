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

export type CreateSessionResponse = {
  thread_id: string;
  status: string;
  created_at: string;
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
  createRun(threadId: string, message: string, idempotencyKey: string): Promise<CreateRunResponse>;
  getRunStatus(threadId: string, runId: string): Promise<RunStatusPayload>;
  listMessages(threadId: string): Promise<ListMessagesResponse>;
  editMessage(threadId: string, messageId: string, content: string): Promise<EditMessageResponse>;
  editAndRerun(threadId: string, messageId: string, content: string): Promise<RunStatusPayload>;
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

  async submitTurn(threadId: string, message: string): Promise<RunStatusPayload> {
    const idempotencyKey = `idem_${Date.now()}_${Math.random().toString(16).slice(2, 10)}`;
    const run = await this.createRun(threadId, message, idempotencyKey);

    return this.pollUntilTerminal(threadId, run.run_id);
  }

  private async pollUntilTerminal(threadId: string, runId: string): Promise<RunStatusPayload> {
    let latest = await this.getRunStatus(threadId, runId);

    const terminal = new Set(["completed", "failed", "failed_terminal", "cancelled"]);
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
        ...(init.headers ?? {}),
      },
    });

    if (!response.ok) {
      throw new Error(`runtime request failed: ${response.status}`);
    }
    return (await response.json()) as T;
  }
}

export const runtimeClient: RuntimeClient = new HttpRuntimeClient();
