import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import RunTimeline, { TimelineEvent } from '../features/chat/components/RunTimeline';

function buildEvents(): TimelineEvent[] {
  return [
    {
      event_seq: 1,
      event_type: 'step.progress',
      thread_id: 'th-us4',
      run_id: 'run-us4',
      trace_id: 'trace-us4',
      timestamp: '2026-03-30T10:00:00Z',
      payload: {
        step_id: 'step_1',
        step_type: 'planning',
        status: 'succeeded',
        input_summary: '初始需求',
      },
    },
    {
      event_seq: 2,
      event_type: 'tool_call.started',
      thread_id: 'th-us4',
      run_id: 'run-us4',
      trace_id: 'trace-us4',
      timestamp: '2026-03-30T10:00:01Z',
      payload: {
        tool_call_id: 'tc_1',
        step_id: 'step_2',
        tool_name: 'web_research',
        tool_source: 'mcp_remote',
        input_digest: 'query=钢结构方案',
      },
    },
    {
      event_seq: 3,
      event_type: 'tool_call.completed',
      thread_id: 'th-us4',
      run_id: 'run-us4',
      trace_id: 'trace-us4',
      timestamp: '2026-03-30T10:00:03Z',
      payload: {
        tool_call_id: 'tc_1',
        status: 'success',
        duration_ms: 1200,
        output_digest: 'found 3 references',
      },
    },
  ];
}

describe('US4 tool visualization timeline', () => {
  it('renders steps and tool call summaries in order', () => {
    render(<RunTimeline events={buildEvents()} />);

    const items = screen.getAllByTestId('run-timeline-item');
    expect(items).toHaveLength(3);

    expect(screen.getByText(/step.progress/i)).toBeInTheDocument();
    expect(screen.getByText(/tool_call.started/i)).toBeInTheDocument();
    expect(screen.getByText(/tool_call.completed/i)).toBeInTheDocument();

    expect(screen.getByText(/输入摘要: 初始需求/)).toBeInTheDocument();
    expect(screen.getByText(/输出摘要: found 3 references/)).toBeInTheDocument();
    expect(screen.getByText(/耗时: 1200ms/)).toBeInTheDocument();
  });
});
