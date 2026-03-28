import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import AgentRuntimePanel from '../../features/agent/AgentRuntimePanel';

const executeMock = vi.fn();
const refreshMock = vi.fn();
const retryMock = vi.fn();
const resumeMock = vi.fn();
const disconnectMock = vi.fn();

vi.mock('../../hooks/useAgentRuntime', () => ({
  useAgentRuntime: () => ({
    taskId: 'task-1',
    status: { status: 'running' },
    events: [{ type: 'progress', task_id: 'task-1', seq: 1, status: 'running' }],
    isConnected: true,
    actions: {
      execute: executeMock,
      refresh: refreshMock,
      retry: retryMock,
      resume: resumeMock,
      disconnect: disconnectMock,
    },
  }),
}));

describe('AgentRuntimePanel integration', () => {
  it('renders runtime state and triggers actions', () => {
    render(<AgentRuntimePanel />);

    expect(screen.getByTestId('agent-runtime-panel')).toBeInTheDocument();
    expect(screen.getByText(/task_id: task-1/)).toBeInTheDocument();
    expect(screen.getByText(/status: running/)).toBeInTheDocument();
    expect(screen.getByText(/ws: connected/)).toBeInTheDocument();

    fireEvent.click(screen.getByText('执行'));
    fireEvent.click(screen.getByText('刷新状态'));
    fireEvent.click(screen.getByText('重试'));
    fireEvent.click(screen.getByText('恢复订阅'));
    fireEvent.click(screen.getByText('断开订阅'));

    expect(executeMock).toHaveBeenCalledTimes(1);
    expect(refreshMock).toHaveBeenCalledTimes(1);
    expect(retryMock).toHaveBeenCalledTimes(1);
    expect(resumeMock).toHaveBeenCalledTimes(1);
    expect(disconnectMock).toHaveBeenCalledTimes(1);
  });
});
