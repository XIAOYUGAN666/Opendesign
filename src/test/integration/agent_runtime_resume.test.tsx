import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi, beforeEach } from 'vitest';

import { useAgentRuntime } from '../../hooks/useAgentRuntime';

const {
  executeTaskMock,
  getTaskStatusMock,
  retryTaskMock,
  connectAgentWsMock,
} = vi.hoisted(() => ({
  executeTaskMock: vi.fn(),
  getTaskStatusMock: vi.fn(),
  retryTaskMock: vi.fn(),
  connectAgentWsMock: vi.fn(),
}));

vi.mock('../../features/agent/api', () => ({
  executeTask: executeTaskMock,
  getTaskStatus: getTaskStatusMock,
  retryTask: retryTaskMock,
}));

vi.mock('../../features/agent/ws', () => ({
  connectAgentWs: connectAgentWsMock,
}));

function Harness() {
  const { actions, events } = useAgentRuntime();

  return (
    <div>
      <button onClick={() => void actions.execute('prompt', 'openai:gpt-4.1-mini')}>execute</button>
      <button onClick={() => actions.resume()}>resume</button>
      <div data-testid="event-count">{events.length}</div>
    </div>
  );
}

describe('agent runtime resume integration', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    executeTaskMock.mockResolvedValue({
      task_id: 'task-1',
      status: 'pending',
      trace_id: 'tr-1',
      run_id: 'run-1',
    });

    connectAgentWsMock.mockImplementation((taskId: string, onEvent: (event: unknown) => void, options?: { lastEventSeq?: number }) => {
      if (options?.lastEventSeq === 0) {
        onEvent({ type: 'progress', task_id: taskId, seq: 5, status: 'running' });
      }
      return { close: vi.fn() };
    });
  });

  it('resumes websocket using latest sequence', async () => {
    render(<Harness />);

    fireEvent.click(screen.getByText('execute'));

    await waitFor(() => {
      expect(screen.getByTestId('event-count')).toHaveTextContent('1');
    });

    fireEvent.click(screen.getByText('resume'));

    await waitFor(() => {
      expect(connectAgentWsMock).toHaveBeenCalledTimes(2);
    });

    expect(connectAgentWsMock).toHaveBeenNthCalledWith(2, 'task-1', expect.any(Function), expect.objectContaining({ lastEventSeq: 5 }));
  });
});
