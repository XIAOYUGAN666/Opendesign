export type RuntimeTaskStatus =
  | 'queued'
  | 'running'
  | 'completed'
  | 'failed'
  | 'cancelled';

export type RuntimeEventType =
  | 'resume_ack'
  | 'progress'
  | 'heartbeat'
  | 'result'
  | 'error'
  | 'retry'
  | 'cancel_ack';

export interface RuntimeEventBase {
  type: RuntimeEventType | string;
  task_id: string;
  seq?: number;
  trace_id?: string;
  run_id?: string;
  tenant_id?: string;
  client_id?: string;
  session_id?: string;
  user_id?: string;
  ts?: string;
}

export interface RuntimeProgressEvent extends RuntimeEventBase {
  type: 'progress';
  seq: number;
  status: 'running';
  step_index?: number;
  message?: string;
}

export interface RuntimeResultEvent extends RuntimeEventBase {
  type: 'result';
  seq: number;
  status: 'completed';
  output: string;
}

export interface RuntimeErrorEvent extends RuntimeEventBase {
  type: 'error';
  seq: number;
  code: string;
  message: string;
}

export interface RuntimeCancelAckEvent extends RuntimeEventBase {
  type: 'cancel_ack';
  seq: number;
  status: 'cancelled';
  message?: string;
}

export interface RuntimeHeartbeatEvent extends RuntimeEventBase {
  type: 'heartbeat';
  seq: number;
  ts: string;
}

export interface RuntimeResumeAckEvent extends RuntimeEventBase {
  type: 'resume_ack';
  from_seq: number;
  to_seq: number;
}

export type AgentRuntimeEvent =
  | RuntimeProgressEvent
  | RuntimeResultEvent
  | RuntimeErrorEvent
  | RuntimeCancelAckEvent
  | RuntimeHeartbeatEvent
  | RuntimeResumeAckEvent
  | RuntimeEventBase;
