import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import AssistantRuntimeSurface from '../features/agent/AssistantRuntimeSurface';
import AssistantConfigPanel from '../features/agent/AssistantConfigPanel';

const {
  getActiveConfigMock,
  listConfigAuditMock,
  createConfigVersionMock,
  rollbackConfigVersionMock,
} = vi.hoisted(() => ({
  getActiveConfigMock: vi.fn(),
  listConfigAuditMock: vi.fn(),
  createConfigVersionMock: vi.fn(),
  rollbackConfigVersionMock: vi.fn(),
}));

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

vi.mock('../features/agent/api', () => ({
  getActiveConfig: getActiveConfigMock,
  listConfigAudit: listConfigAuditMock,
  createConfigVersion: createConfigVersionMock,
  rollbackConfigVersion: rollbackConfigVersionMock,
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

  it('renders config visibility and scope hint', async () => {
    getActiveConfigMock.mockResolvedValue({
      version_id: 'cfg_1',
      tenant_id: 'demo-tenant',
      model_profile: 'openai:gpt-4.1-mini',
      prompt_template: '你是结构助手',
      tool_profile: 'default',
      note: '',
      active: true,
      created_by: 'owner',
      created_at: '2026-03-29T00:00:00+00:00',
    });
    listConfigAuditMock.mockResolvedValue({ events: [] });

    render(React.createElement(AssistantConfigPanel));

    expect(await screen.findByTestId('assistant-config-panel')).toBeInTheDocument();
    expect(screen.getByText(/配置变更仅影响新会话/)).toBeInTheDocument();
    expect(screen.getByText(/当前生效版本/)).toBeInTheDocument();
  });
});
