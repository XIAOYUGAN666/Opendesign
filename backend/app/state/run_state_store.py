from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class ThreadRecord(BaseModel):
    thread_id: str
    owner_user_id: str
    status: str = "active"
    title: str = ""
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class RunRecord(BaseModel):
    run_id: str
    thread_id: str
    status: str = "queued"
    trace_id: str
    retry_count: int = 0
    max_retry: int = 3
    final_answer: str | None = None
    error_code: str | None = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class StepRecord(BaseModel):
    step_id: str
    run_id: str
    seq: int
    step_type: str
    status: str = "pending"
    summary: str = ""


class ToolCallRecord(BaseModel):
    tool_call_id: str
    run_id: str
    step_id: str
    tool_name: str
    tool_source: str
    status: str = "initiated"
    input_digest: str
    output_digest: str | None = None


class CitationRecord(BaseModel):
    citation_id: str
    run_id: str
    source_type: str
    source_ref: str
    snippet: str
    confidence: float = Field(ge=0.0, le=1.0)


class MessageRecord(BaseModel):
    message_id: str
    thread_id: str
    role: str
    content: str
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class RunStateStore:
    """Thread/Run/Step/ToolCall/Citation 基础读写接口。"""

    def __init__(self) -> None:
        self._threads: dict[str, ThreadRecord] = {}
        self._runs: dict[str, RunRecord] = {}
        self._steps: dict[str, list[StepRecord]] = {}
        self._tool_calls: dict[str, list[ToolCallRecord]] = {}
        self._citations: dict[str, list[CitationRecord]] = {}
        self._messages: dict[str, list[MessageRecord]] = {}

    async def upsert_thread(self, payload: ThreadRecord) -> ThreadRecord:
        now = datetime.now(timezone.utc).isoformat()
        current = self._threads.get(payload.thread_id)
        merged = payload.model_copy()
        if current is not None:
            merged.created_at = current.created_at
        merged.updated_at = now
        self._threads[payload.thread_id] = merged
        return merged.model_copy()

    async def get_thread(self, *, thread_id: str) -> ThreadRecord | None:
        value = self._threads.get(thread_id)
        return value.model_copy() if value else None

    async def upsert_run(self, payload: RunRecord) -> RunRecord:
        now = datetime.now(timezone.utc).isoformat()
        current = self._runs.get(payload.run_id)
        merged = payload.model_copy()
        if current is not None:
            merged.created_at = current.created_at
        merged.updated_at = now
        self._runs[payload.run_id] = merged
        return merged.model_copy()

    async def get_run(self, *, run_id: str) -> RunRecord | None:
        value = self._runs.get(run_id)
        return value.model_copy() if value else None

    async def list_runs(self, *, thread_id: str) -> list[RunRecord]:
        return [item.model_copy() for item in self._runs.values() if item.thread_id == thread_id]

    async def append_step(self, payload: StepRecord) -> StepRecord:
        bucket = self._steps.setdefault(payload.run_id, [])
        bucket.append(payload.model_copy())
        bucket.sort(key=lambda item: item.seq)
        return payload.model_copy()

    async def list_steps(self, *, run_id: str) -> list[StepRecord]:
        return [item.model_copy() for item in self._steps.get(run_id, [])]

    async def append_tool_call(self, payload: ToolCallRecord) -> ToolCallRecord:
        bucket = self._tool_calls.setdefault(payload.run_id, [])
        bucket.append(payload.model_copy())
        return payload.model_copy()

    async def list_tool_calls(self, *, run_id: str) -> list[ToolCallRecord]:
        return [item.model_copy() for item in self._tool_calls.get(run_id, [])]

    async def append_citation(self, payload: CitationRecord) -> CitationRecord:
        bucket = self._citations.setdefault(payload.run_id, [])
        bucket.append(payload.model_copy())
        return payload.model_copy()

    async def list_citations(self, *, run_id: str) -> list[CitationRecord]:
        return [item.model_copy() for item in self._citations.get(run_id, [])]

    async def append_thread_message(self, payload: MessageRecord) -> MessageRecord:
        bucket = self._messages.setdefault(payload.thread_id, [])
        bucket.append(payload.model_copy())
        bucket.sort(key=lambda item: item.created_at)
        return payload.model_copy()

    async def list_thread_messages(self, *, thread_id: str, limit: int = 50) -> list[MessageRecord]:
        bucket = self._messages.get(thread_id, [])
        if limit <= 0:
            return []
        start = max(0, len(bucket) - limit)
        return [item.model_copy() for item in bucket[start:]]

    async def build_thread_context(self, *, thread_id: str, max_messages: int = 8) -> str:
        messages = await self.list_thread_messages(thread_id=thread_id, limit=max(1, max_messages))
        lines: list[str] = []
        for item in messages:
            role = item.role.strip().lower() or "unknown"
            content = item.content.strip()
            if not content:
                continue
            lines.append(f"{role}: {content}")
        return "\n".join(lines)

    def reset_for_tests(self) -> None:
        self._threads.clear()
        self._runs.clear()
        self._steps.clear()
        self._tool_calls.clear()
        self._citations.clear()
        self._messages.clear()


RUN_STATE_STORE = RunStateStore()
