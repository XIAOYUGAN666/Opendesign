export interface ExecuteRequest {
  input_prompt: string;
  model_profile: string;
  context?: { session_id?: string };
}

export class AgentApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'AgentApiError';
    this.status = status;
  }
}

export interface ExecuteResponse {
  task_id: string;
  status: string;
  trace_id: string;
  run_id: string;
}

export interface TaskStatusResponse {
  task_id: string;
  status: string;
  current_step_index: number;
  retry_count: number;
  last_updated: string;
  error: Record<string, unknown> | null;
}

const API_BASE = '/api/agent';
const AGENT_TENANT_ID = import.meta.env.VITE_AGENT_TENANT_ID ?? 'opendesign-prod';
const AGENT_CLIENT_ID = import.meta.env.VITE_AGENT_CLIENT_ID ?? 'web-console';
const AGENT_API_KEY = import.meta.env.VITE_AGENT_API_KEY ?? 'dev-local-key';

function defaultHeaders(): HeadersInit {
  return {
    'Content-Type': 'application/json',
    'X-Tenant-Id': AGENT_TENANT_ID,
    'X-Client-Id': AGENT_CLIENT_ID,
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
    throw new AgentApiError(`request failed: ${res.status}`, res.status);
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
