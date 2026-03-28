import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { buildAgentWsUrl, connectAgentWs } from '../../features/agent/ws';

class MockWebSocket {
  static instances: MockWebSocket[] = [];

  url: string;
  onmessage: ((event: { data: string }) => void) | null = null;
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;

  constructor(url: string) {
    this.url = url;
    MockWebSocket.instances.push(this);
  }

  close() {
    this.onclose?.();
  }
}

describe('agent websocket client', () => {
  beforeEach(() => {
    MockWebSocket.instances = [];
    vi.stubGlobal('WebSocket', MockWebSocket as unknown as typeof WebSocket);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('builds ws url with resume query', () => {
    const url = buildAgentWsUrl('task-1', 12);
    expect(url).toContain('/ws/agent/task-1');
    expect(url).toContain('last_event_seq=12');
  });

  it('parses valid events and maps invalid payloads to BAD_EVENT', () => {
    const events: unknown[] = [];
    connectAgentWs('task-1', (event) => {
      events.push(event);
    });

    const ws = MockWebSocket.instances[0];
    ws.onmessage?.({ data: JSON.stringify({ type: 'progress', task_id: 'task-1', seq: 2, status: 'running' }) });
    ws.onmessage?.({ data: 'not-json' });

    expect(events).toHaveLength(2);
    expect(events[0]).toMatchObject({ type: 'progress', seq: 2 });
    expect(events[1]).toMatchObject({ type: 'error', code: 'BAD_EVENT' });
  });
});
