export type AuditLogItem = {
  audit_id: string;
  actor_id: string;
  actor_role: string;
  action: string;
  target_type: string;
  target_id: string;
  result: string;
  trace_id: string | null;
  run_id: string | null;
  thread_id: string | null;
  details: Record<string, unknown>;
  created_at: string;
};

export type AuditQueryInput = {
  actor_id?: string;
  target_type?: string;
  action?: string;
  result?: string;
  trace_id?: string;
  run_id?: string;
  thread_id?: string;
  tool_name?: string;
  start_at?: string;
  end_at?: string;
  limit?: number;
};

export type AuditQueryResponse = {
  items: AuditLogItem[];
  filters: AuditQueryInput;
};

class AuditClient {
  constructor(private readonly baseUrl: string = "/api/v1/admin") {}

  async query(input: AuditQueryInput = {}): Promise<AuditQueryResponse> {
    const params = new URLSearchParams();
    Object.entries(input).forEach(([key, value]) => {
      if (value === undefined || value === null) {
        return;
      }
      const text = String(value).trim();
      if (!text) {
        return;
      }
      params.set(key, text);
    });

    const suffix = params.toString();
    const path = suffix ? `/audits?${suffix}` : "/audits";
    return this.request<AuditQueryResponse>(path, { method: "GET" });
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
      throw new Error(`audit request failed: ${response.status}`);
    }

    return (await response.json()) as T;
  }
}

export const auditClient = new AuditClient();
