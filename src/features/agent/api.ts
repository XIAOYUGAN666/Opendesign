import type { RuntimeTaskStatus } from './runtimeTypes';

export interface ExecuteRequest {
  input_prompt: string;
  model_profile: string;
  context?: { session_id?: string };
}

export class AgentApiError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(message: string, status: number, code = 'HTTP_ERROR', details?: unknown) {
    super(message);
    this.name = 'AgentApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export interface ExecuteResponse {
  task_id: string;
  status: RuntimeTaskStatus;
  trace_id: string;
  run_id: string;
  queue_position?: number;
}

export interface TaskStatusResponse {
  task_id: string;
  status: RuntimeTaskStatus;
  current_step_index: number;
  retry_count: number;
  last_updated: string;
  summary?: string | null;
  error_code?: string | null;
  can_retry?: boolean | null;
  error: Record<string, unknown> | null;
}

export interface SessionHistoryMessage {
  message_id: string;
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: string;
  stream_state: string;
  created_at: string;
}

export interface SessionHistoryResponse {
  session_id: string;
  owner_user_id: string;
  last_task_id?: string | null;
  messages: SessionHistoryMessage[];
}

export interface AssistantConfigVersion {
  version_id: string;
  tenant_id: string;
  model_profile: string;
  prompt_template: string;
  tool_profile: string;
  note: string;
  active: boolean;
  created_by: string;
  created_at: string;
}

export interface AssistantConfigCreateRequest {
  model_profile: string;
  prompt_template: string;
  tool_profile: string;
  note?: string;
}

export interface AssistantConfigAuditEvent {
  event_id: string;
  action: string;
  version_id: string;
  actor_user_id: string;
  payload: Record<string, unknown>;
  created_at: string;
}

const API_BASE = '/api/agent';
const AGENT_TENANT_ID = import.meta.env.VITE_AGENT_TENANT_ID ?? 'opendesign-prod';
const AGENT_CLIENT_ID = import.meta.env.VITE_AGENT_CLIENT_ID ?? 'web-console';
const AGENT_USER_ID = import.meta.env.VITE_AGENT_USER_ID ?? 'local-user';
const AGENT_API_KEY = import.meta.env.VITE_AGENT_API_KEY ?? 'dev-local-key';

function defaultHeaders(): HeadersInit {
  return {
    'Content-Type': 'application/json',
    'X-Tenant-Id': AGENT_TENANT_ID,
    'X-Client-Id': AGENT_CLIENT_ID,
    'X-User-Id': AGENT_USER_ID,
    Authorization: `Bearer ${AGENT_API_KEY}`,
  };
}

async function requestJson<T>(path: string, init: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...defaultHeaders(),
      ...(init.headers ?? {}),
    },
  });

  if (!res.ok) {
    let message = `request failed: ${res.status}`;
    let code = 'HTTP_ERROR';
    let details: unknown;

    try {
      const payload = (await res.json()) as { detail?: unknown };
      details = payload.detail;
      if (typeof details === 'object' && details !== null) {
        const detailRecord = details as Record<string, unknown>;
        if (typeof detailRecord.message === 'string') {
          message = detailRecord.message;
        }
        if (typeof detailRecord.code === 'string') {
          code = detailRecord.code;
        }
      }
    } catch {
      // Ignore non-JSON error body and use default message.
    }

    throw new AgentApiError(message, res.status, code, details);
  }

  return (await res.json()) as T;
}

export async function executeTask(payload: ExecuteRequest): Promise<ExecuteResponse> {
  return requestJson<ExecuteResponse>('/execute', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function getTaskStatus(taskId: string): Promise<TaskStatusResponse> {
  return requestJson<TaskStatusResponse>(`/${taskId}/status`, {
    method: 'GET',
  });
}

export async function retryTask(taskId: string): Promise<TaskStatusResponse> {
  return requestJson<TaskStatusResponse>(`/${taskId}/retry`, {
    method: 'POST',
  });
}

export async function cancelTask(taskId: string): Promise<TaskStatusResponse> {
  return requestJson<TaskStatusResponse>(`/${taskId}/cancel`, {
    method: 'POST',
  });
}

export async function getSessionHistory(sessionId: string): Promise<SessionHistoryResponse> {
  return requestJson<SessionHistoryResponse>(`/sessions/${sessionId}/history`, {
    method: 'GET',
  });
}

export async function createConfigVersion(payload: AssistantConfigCreateRequest): Promise<AssistantConfigVersion> {
  return requestJson<AssistantConfigVersion>('/config/versions', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function getActiveConfig(): Promise<AssistantConfigVersion> {
  return requestJson<AssistantConfigVersion>('/config/active', {
    method: 'GET',
  });
}

export async function rollbackConfigVersion(versionId: string): Promise<AssistantConfigVersion> {
  return requestJson<AssistantConfigVersion>(`/config/${versionId}/rollback`, {
    method: 'POST',
  });
}

export async function listConfigAudit(limit = 50): Promise<{ events: AssistantConfigAuditEvent[] }> {
  return requestJson<{ events: AssistantConfigAuditEvent[] }>(`/config/audit?limit=${limit}`, {
    method: 'GET',
  });
}
