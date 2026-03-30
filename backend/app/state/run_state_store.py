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
    version: int = 1
    edited_from_message_id: str | None = None
    origin_message_id: str | None = None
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
        message = payload.model_copy()
        if not message.origin_message_id:
            message.origin_message_id = message.message_id
        bucket.append(message)
        bucket.sort(key=lambda item: item.created_at)
        return message.model_copy()

    async def get_thread_message(self, *, thread_id: str, message_id: str) -> MessageRecord | None:
        bucket = self._messages.get(thread_id, [])
        for item in bucket:
            if item.message_id == message_id:
                return item.model_copy()
        return None

    async def edit_thread_message(self, *, thread_id: str, message_id: str, new_content: str) -> MessageRecord | None:
        bucket = self._messages.get(thread_id, [])
        target: MessageRecord | None = None
        for item in bucket:
            if item.message_id == message_id:
                target = item
                break
        if target is None:
            return None

        origin_id = target.origin_message_id or target.message_id
        related = [item for item in bucket if (item.origin_message_id or item.message_id) == origin_id]
        next_version = max((item.version for item in related), default=1) + 1
        edited = MessageRecord(
            message_id=f"{origin_id}.v{next_version}",
            thread_id=thread_id,
            role=target.role,
            content=new_content,
            version=next_version,
            edited_from_message_id=target.message_id,
            origin_message_id=origin_id,
        )
        return await self.append_thread_message(edited)

    async def list_thread_messages(self, *, thread_id: str, limit: int = 50) -> list[MessageRecord]:
        bucket = self._messages.get(thread_id, [])
        if limit <= 0:
            return []
        start = max(0, len(bucket) - limit)
        return [item.model_copy() for item in bucket[start:]]

    @staticmethod
    def _collapse_latest_versions(messages: list[MessageRecord]) -> list[MessageRecord]:
        order: list[str] = []
        latest_by_origin: dict[str, MessageRecord] = {}
        for item in messages:
            origin = item.origin_message_id or item.message_id
            if origin not in latest_by_origin:
                order.append(origin)
            latest_by_origin[origin] = item
        return [latest_by_origin[origin].model_copy() for origin in order]

    async def build_thread_context(self, *, thread_id: str, max_messages: int = 8) -> str:
        messages = await self.list_thread_messages(thread_id=thread_id, limit=200)
        collapsed = self._collapse_latest_versions(messages)
        selected = collapsed[-max(1, max_messages) :]
        lines: list[str] = []
        for item in selected:
            role = item.role.strip().lower() or "unknown"
            content = item.content.strip()
            if not content:
                continue
            lines.append(f"{role}: {content}")
        return "\n".join(lines)

    async def build_thread_context_until_message(
        self,
        *,
        thread_id: str,
        until_message_id: str,
        max_messages: int = 8,
    ) -> str:
        bucket = self._messages.get(thread_id, [])
        if not bucket:
            return ""

        target_index = -1
        for index, item in enumerate(bucket):
            if item.message_id == until_message_id:
                target_index = index
                break
        if target_index < 0:
            return ""

        selected = bucket[: target_index + 1]
        collapsed = self._collapse_latest_versions(selected)
        trimmed = collapsed[-max(1, max_messages) :]
        lines: list[str] = []
        for item in trimmed:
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
