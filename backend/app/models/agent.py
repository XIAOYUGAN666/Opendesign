from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    queued = "queued"
    pending = "pending"
    running = "running"
    failed = "failed"
    retrying = "retrying"
    completed = "completed"
    cancelled = "cancelled"


class StepStatus(str, Enum):
    pending = "pending"
    running = "running"
    failed = "failed"
    completed = "completed"


class AgentTaskModel(BaseModel):
    task_id: str
    tenant_id: str
    client_id: str
    user_id: str | None = None
    input_prompt: str
    status: TaskStatus = TaskStatus.pending
    current_step_index: int = 0
    retry_count: int = 0
    max_retries: int = 3
    trace_id: str
    run_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class AgentStepModel(BaseModel):
    step_id: str
    task_id: str
    tenant_id: str
    index: int
    name: str
    step_type: str
    status: StepStatus = StepStatus.pending
    input_summary: str = ""
    output_summary: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    duration_ms: int | None = None


class ExecuteRequestModel(BaseModel):
    input_prompt: str
    model_profile: str
    context: dict[str, str] | None = None


class ExecuteResponseModel(BaseModel):
    task_id: str
    status: TaskStatus
    trace_id: str
    run_id: str
    queue_position: int | None = None


class StatusResponseModel(BaseModel):
    task_id: str
    status: TaskStatus
    current_step_index: int
    retry_count: int
    last_updated: str
    summary: str | None = None
    error_code: str | None = None
    can_retry: bool | None = None
    error: dict | None = None
