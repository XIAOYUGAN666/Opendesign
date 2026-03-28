import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest';

import { AgentApiError, executeTask, getTaskStatus, retryTask } from '../../features/agent/api';

describe('agent api client', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('calls execute endpoint with expected payload and headers', async () => {
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          task_id: 'task-1',
          status: 'pending',
          trace_id: 'tr-1',
          run_id: 'run-1',
        }),
        { status: 200 },
      ),
    );

    const result = await executeTask({ input_prompt: 'p1', model_profile: 'openai:gpt-4.1-mini' });

    expect(result.task_id).toBe('task-1');
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/agent/execute', expect.objectContaining({ method: 'POST' }));

    const args = fetchMock.mock.calls[0][1] as RequestInit;
    const headers = args.headers as Record<string, string>;
    expect(headers['X-Tenant-Id']).toBe('opendesign-prod');
    expect(headers['X-Client-Id']).toBe('web-console');
    expect(headers.Authorization).toBe('Bearer dev-local-key');
    expect(args.body).toBe(JSON.stringify({ input_prompt: 'p1', model_profile: 'openai:gpt-4.1-mini' }));
  });

  it('calls status and retry endpoints', async () => {
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          task_id: 'task-1',
          status: 'running',
          current_step_index: 1,
          retry_count: 0,
          last_updated: '2026-03-28T00:00:00Z',
          error: null,
        }),
        { status: 200 },
      ),
    );
    fetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          task_id: 'task-1',
          status: 'retrying',
          current_step_index: 1,
          retry_count: 1,
          last_updated: '2026-03-28T00:00:01Z',
          error: null,
        }),
        { status: 200 },
      ),
    );

    const status = await getTaskStatus('task-1');
    const retry = await retryTask('task-1');

    expect(status.status).toBe('running');
    expect(retry.status).toBe('retrying');
    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      '/api/agent/task-1/status',
      expect.objectContaining({ method: 'GET' }),
    );
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      '/api/agent/task-1/retry',
      expect.objectContaining({ method: 'POST' }),
    );
  });

  it('throws AgentApiError when response is not ok', async () => {
    const fetchMock = vi.mocked(fetch);
    fetchMock.mockResolvedValueOnce(new Response('boom', { status: 503 }));

    const error = await executeTask({ input_prompt: 'p1', model_profile: 'openai:gpt-4.1-mini' }).catch((err) => err);
    expect(error).toBeInstanceOf(AgentApiError);
    expect((error as AgentApiError).status).toBe(503);
  });
});
