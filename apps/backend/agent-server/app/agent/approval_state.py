from __future__ import annotations

import json
from dataclasses import dataclass
from uuid import UUID

import httpx
from pydantic import ValidationError

from app.agent.params.middleware.approval.interrupts import ApprovalInterruptPayload
from app.agent.run_context import EffectiveRunContext
from app.project_runtime.environment import PermissionProfileControlEnvironment

# The official state endpoint includes transcript/tool results. Keep its bound
# distinct from the 64 KiB client decision envelope; oversized state fails closed.
_MAX_STATE_BYTES = 8 * 1024 * 1024


class ApprovalStateError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class PendingApprovalInterrupt:
    interrupt_id: str
    payload: ApprovalInterruptPayload


@dataclass(frozen=True, slots=True)
class PendingApprovalSnapshot:
    thread_id: UUID
    effective_run_context: EffectiveRunContext
    interrupts: tuple[PendingApprovalInterrupt, ...]


class ApprovalStateClient:
    """Read the current server-owned Thread state without exposing a new route."""

    def __init__(self, environment: PermissionProfileControlEnvironment) -> None:
        self._environment = environment

    async def read_pending(self, thread_id: UUID) -> PendingApprovalSnapshot | None:
        payload = await self._get_state(thread_id)
        if not isinstance(payload, dict):
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
        values = payload.get("values")
        tasks = payload.get("tasks")
        if not isinstance(tasks, list):
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
        raw_interrupts: list[object] = []
        for task in tasks:
            if not isinstance(task, dict):
                raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
            task_interrupts = task.get("interrupts", [])
            if not isinstance(task_interrupts, list):
                raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
            raw_interrupts.extend(task_interrupts)
        if not raw_interrupts:
            return None
        if not isinstance(values, dict):
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
        try:
            effective = EffectiveRunContext.model_validate(
                values["effective_run_context"]
            )
        except (KeyError, ValidationError) as error:
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE") from error
        if effective.thread_id != thread_id:
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
        interrupts: list[PendingApprovalInterrupt] = []
        seen_ids: set[str] = set()
        for value in raw_interrupts:
            if not isinstance(value, dict) or set(value) - {
                "id",
                "value",
                "when",
                "ns",
                "resumable",
            }:
                raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
            interrupt_id = value.get("id")
            if (
                not isinstance(interrupt_id, str)
                or not interrupt_id
                or len(interrupt_id) > 512
                or interrupt_id in seen_ids
                or any(
                    ord(character) < 32 or ord(character) == 127
                    for character in interrupt_id
                )
            ):
                raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
            try:
                interrupt = ApprovalInterruptPayload.model_validate(value.get("value"))
            except ValidationError as error:
                raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE") from error
            seen_ids.add(interrupt_id)
            interrupts.append(PendingApprovalInterrupt(interrupt_id, interrupt))
        return PendingApprovalSnapshot(thread_id, effective, tuple(interrupts))

    async def _get_state(self, thread_id: UUID) -> object:
        timeout = httpx.Timeout(timeout=5.0, connect=2.0, read=3.0, write=3.0)
        try:
            async with httpx.AsyncClient(
                trust_env=False, follow_redirects=False, timeout=timeout
            ) as client, client.stream(
                "GET",
                f"{self._environment.agent_server_url}/threads/{thread_id}/state",
                headers={
                    "Authorization": "Bearer "
                    + self._environment.agent_server_runtime_token.get_secret_value()
                },
            ) as response:
                return await _read_state_response(response)
        except httpx.HTTPError as error:
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE") from error


async def _read_state_response(response: httpx.Response) -> object:
    if response.status_code == 404:
        raise ApprovalStateError("APPROVAL_INTERRUPT_STALE")
    if response.status_code != 200:
        raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
    declared = response.headers.get("content-length")
    try:
        if declared is not None and (
            int(declared) < 0 or int(declared) > _MAX_STATE_BYTES
        ):
            raise ValueError
    except ValueError as error:
        raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE") from error
    content = bytearray()
    async for chunk in response.aiter_bytes():
        content.extend(chunk)
        if len(content) > _MAX_STATE_BYTES:
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
    try:
        return json.loads(content)
    except ValueError as error:
        raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE") from error
