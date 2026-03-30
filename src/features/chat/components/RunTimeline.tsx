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

export default function RunTimeline({ events }: RunTimelineProps) {
  const ordered = [...events].sort((a, b) => a.event_seq - b.event_seq);

  return (
    <section data-testid="run-timeline">
      <ol>
        {ordered.map((event) => {
          const inputSummary = textValue(event.payload.input_summary);
          const outputSummary = textValue(event.payload.output_summary ?? event.payload.output_digest);
          const duration = textValue(event.payload.duration_ms);

          return (
            <li key={`${event.run_id}_${event.event_seq}`} data-testid="run-timeline-item">
              <div>{event.event_type}</div>
              <div>{event.timestamp}</div>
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
