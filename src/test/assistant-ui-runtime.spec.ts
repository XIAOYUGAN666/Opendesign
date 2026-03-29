import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import AssistantRuntimeSurface from '../features/agent/AssistantRuntimeSurface';

vi.mock('@assistant-ui/react', () => ({
  AssistantRuntimeProvider: ({ children }: { children: React.ReactNode }) =>
    React.createElement('div', null, children),
  useExternalStoreRuntime: () => ({}),
}));

vi.mock('@assistant-ui/react-ui', () => ({
  Thread: () => React.createElement('div', { 'data-testid': 'assistant-thread' }, 'assistant-thread'),
}));

vi.mock('../features/agent/useAssistantRuntime', () => ({
  useAssistantRuntime: () => ({
    runtime: {},
    taskId: 'task-us1',
    status: { status: 'running' },
    isConnected: true,
    sessionId: 'session-us1',
    toolStates: [
      {
        seq: 1,
        tool_name: 'analyze_beam',
        status: 'running',
        input_summary: 'span=6m',
      },
    ],
    retry: vi.fn(),
    refresh: vi.fn(),
  }),
}));

describe('assistant-ui runtime integration', () => {
  it('renders stream surface and runtime metadata', () => {
    render(React.createElement(AssistantRuntimeSurface));

    expect(screen.getByTestId('assistant-runtime-surface')).toBeInTheDocument();
    expect(screen.getByTestId('assistant-thread')).toBeInTheDocument();
    expect(screen.getByText(/session: session-us1/)).toBeInTheDocument();
    expect(screen.getByText(/task: task-us1/)).toBeInTheDocument();
    expect(screen.getAllByText(/status: running/).length).toBeGreaterThan(0);
  });

  it('renders tool status card content', () => {
    render(React.createElement(AssistantRuntimeSurface));

    expect(screen.getAllByText('analyze_beam').length).toBeGreaterThan(0);
    expect(screen.getAllByText(/status: running/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/input: span=6m/).length).toBeGreaterThan(0);
  });

  it('reconnect and resume render fallback', () => {
    render(React.createElement(AssistantRuntimeSurface));

    expect(screen.getAllByText(/WS Connected|WS Disconnected/).length).toBeGreaterThan(0);
    expect(screen.getAllByText('刷新状态').length).toBeGreaterThan(0);
  });
  it.todo('T045: 增加配置可见性与生效范围提示集成测试');
});
