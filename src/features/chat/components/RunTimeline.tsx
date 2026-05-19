export type TimelineEvent = {
  event_seq: number;
  event_type: string;
  thread_id: string;
  run_id: string;
  trace_id: string;
  timestamp: string;
  payload: Record<string, unknown>;
};

type RunTimelineProps = {
  events: TimelineEvent[];
};

function textValue(value: unknown): string {
  if (typeof value === 'string') {
    return value;
  }
  if (typeof value === 'number') {
    return String(value);
  }
  return '';
}

function titleForEvent(event: TimelineEvent): string {
  const toolName = textValue(event.payload.tool_name);
  if (event.event_type === 'tool_call.started') {
    return toolName ? `调用工具: ${toolName}` : '调用工具';
  }
  if (event.event_type === 'tool_call.completed') {
    return toolName ? `工具完成: ${toolName}` : '工具完成';
  }
  if (event.event_type === 'tool_call.failed') {
    return toolName ? `工具失败: ${toolName}` : '工具失败';
  }
  if (event.event_type === 'step.progress') {
    return '步骤进度';
  }
  return event.event_type;
}

export default function RunTimeline({ events }: RunTimelineProps) {
  const ordered = [...events].sort((a, b) => a.event_seq - b.event_seq);

  return (
    <section className="run-timeline" data-testid="run-timeline">
      <ol>
        {ordered.map((event) => {
          const inputSummary = textValue(event.payload.input_summary ?? event.payload.input_digest);
          const outputSummary = textValue(event.payload.output_summary ?? event.payload.output_digest ?? event.payload.message);
          const duration = textValue(event.payload.duration_ms);
          const status = textValue(event.payload.status);
          const source = textValue(event.payload.tool_source);

          return (
            <li
              key={`${event.run_id}_${event.event_seq}`}
              className={`run-timeline-item is-${event.event_type.replace(/\./g, '-')}`}
              data-testid="run-timeline-item"
            >
              <div className="run-timeline-title">
                <span>{titleForEvent(event)}</span>
                {status ? <span>{status}</span> : null}
              </div>
              <div className="run-timeline-meta">
                <span>{event.event_type}</span>
                {source ? <span>{source}</span> : null}
                <span>{event.timestamp}</span>
              </div>
              {inputSummary ? <div>{`输入摘要: ${inputSummary}`}</div> : null}
              {outputSummary ? <div>{`输出摘要: ${outputSummary}`}</div> : null}
              {duration ? <div>{`耗时: ${duration}ms`}</div> : null}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
