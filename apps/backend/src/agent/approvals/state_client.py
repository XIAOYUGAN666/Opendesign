from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from uuid import UUID

import httpx
from pydantic import ValidationError

from src.agent.approvals.interrupts import ApprovalInterruptPayload
from src.agent.runtime.run_context import EffectiveRunContext
from src.agent.tools.user_input_contract import USER_INPUT_UI, UserInputPromptV1
from src.agent.workspace.environment import PermissionProfileControlEnvironment
from src.agent.workspace.workspace_draft import DraftReference

# The official state endpoint includes transcript/tool results. Keep its bound
# distinct from the 64 KiB client decision envelope; oversized state fails closed.
_MAX_STATE_BYTES = 8 * 1024 * 1024
_LOGGER = logging.getLogger(__name__)


class ApprovalStateError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class PendingApprovalInterrupt:
    interrupt_id: str
    payload: ApprovalInterruptPayload | UserInputPromptV1


@dataclass(frozen=True, slots=True)
class PendingApprovalSnapshot:
    thread_id: UUID
    effective_run_context: EffectiveRunContext
    interrupts: tuple[PendingApprovalInterrupt, ...]
    workspace_draft: DraftReference | None = None
    pending_actions: tuple[dict[str, object], ...] = ()
    thread_grants: tuple[dict[str, object], ...] = ()
    checkpoint_id: str | None = None
    messages: tuple[dict[str, object], ...] = ()
    writer: str | None = None
    permission_evaluations: tuple[dict[str, object], ...] = ()


class ApprovalStateClient:
    """Read the current server-owned Thread state without exposing a new route."""

    def __init__(self, environment: PermissionProfileControlEnvironment) -> None:
        self._environment = environment

    def _client(self):
        from langgraph_sdk import get_client

        return get_client(
            url=self._environment.agent_server_url,
            api_key=None,
            timeout=_state_request_timeout(),
            headers={
                "authorization": "Bearer "
                + self._environment.agent_server_runtime_token.get_secret_value()
            },
        )

    async def update_for_end(
        self,
        thread_id: UUID,
        checkpoint_id: str,
        patch: dict[str, object] | None,
        as_node: str,
    ) -> dict[str, object]:
        from src.interfaces.langgraph.approval_resume import get_approval_resume_coordinator

        coordinator = get_approval_resume_coordinator()
        payload = {"values": patch, "checkpoint_id": checkpoint_id, "as_node": as_node}
        ticket = coordinator.issue_end_write(thread_id, payload)
        try:
            async with self._client() as client:
                await client.threads.update_state(
                    str(thread_id),
                    patch,
                    checkpoint_id=checkpoint_id,
                    as_node=as_node,
                    headers={"x-task-end-intent": ticket},
                )
                return await client.threads.get_state(str(thread_id))
        finally:
            coordinator.discard_end_write(ticket)

    async def read_attempt(self, identity):
        from src.agent.approvals.gate import (
            ATTEMPT_NAMESPACE,
            ExecutionAttempt,
            attempt_key,
        )

        async with self._client() as client:
            record = await client.store.get_item(
                ATTEMPT_NAMESPACE + (identity.thread_id,), attempt_key(identity)
            )
        if record is None:
            return None
        attempt = ExecutionAttempt.model_validate(record["value"])
        if attempt.identity != identity.storage_value():
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
        return attempt

    async def is_quiescent(self, thread_id: UUID) -> bool:
        async with self._client() as client:
            for status in ("pending", "running"):
                runs = await client.runs.list(str(thread_id), status=status, limit=1)
                if not isinstance(runs, list) or runs:
                    return False
        return True

    async def resume_failed_before_dispatch(self, thread_id: UUID, run_id: UUID) -> bool:
        """A terminal physical error is necessary, never sufficient, to end a claim."""
        try:
            async with self._client() as client:
                actual = await client.runs.get(str(thread_id), str(run_id))
                if (
                    not isinstance(actual, dict)
                    or actual.get("thread_id") != str(thread_id)
                    or actual.get("run_id") != str(run_id)
                    or actual.get("status") != "error"
                ):
                    return False
                for status in ("pending", "running"):
                    runs = await client.runs.list(str(thread_id), status=status, limit=1)
                    if not isinstance(runs, list) or runs:
                        return False
            return True
        except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError):
            # No absence inference from an SDK/transport/validation failure.
            return False

    async def read_scope_terminal(self, scope, admissions):
        """Official acceptance and checkpoint read-back; absence is not rejection."""
        from src.interfaces.langgraph.approval_resume import end_blocks_scope_settlement

        if end_blocks_scope_settlement(scope.thread_id):
            return "retained", set()
        from langgraph_sdk import get_client

        from src.agent.approvals.gate import (
            ATTEMPT_NAMESPACE,
            ExecutionAttempt,
        )
        from src.agent.approvals.types import ActionIdentity
        from src.agent.plugins.run_scope import (
            PLUGIN_ADMISSION_KEY,
            PLUGIN_SCOPE_KEY,
        )

        thread = str(scope.thread_id)
        headers = {
            "authorization": "Bearer "
            + self._environment.agent_server_runtime_token.get_secret_value()
        }

        async def unsettled_attempt_status(client) -> str | None:
            response = await client.store.search_items(
                ATTEMPT_NAMESPACE + (thread,),
                limit=100,
                offset=0,
                filter={
                    "identity": {"logicalRunId": str(scope.logical_run_id)},
                    "state": {"$ne": "completed"},
                },
            )
            if not isinstance(response, dict) or not isinstance(
                response.get("items"), list
            ):
                return "unverifiable"
            for item in response["items"]:
                attempt = ExecutionAttempt.model_validate(item["value"])
                identity = ActionIdentity.from_storage(attempt.identity)
                if (
                    identity.logical_run_id != str(scope.logical_run_id)
                    or identity.thread_id != thread
                    or attempt.state == "completed"
                ):
                    return "unverifiable"
                return "retained"
            return None

        async with get_client(
            url=self._environment.agent_server_url, headers=headers
        ) as client:
            for active_status in ("pending", "running"):
                active = await client.runs.list(
                    thread, limit=100, offset=0, status=active_status
                )
                if not isinstance(active, list):
                    return "unverifiable", set()
                if any(
                    not isinstance(run, dict)
                    or run.get("thread_id") != thread
                    or run.get("status") != active_status
                    for run in active
                ):
                    return "unverifiable", set()
                if active:
                    return "retained", set()
            # A known outstanding attempt already forbids release. Avoid the
            # expensive history/checkpoint reads for that positive evidence;
            # an empty search never authorizes release and is checked again.
            if (attempt_status := await unsettled_attempt_status(client)) is not None:
                return attempt_status, set()
            records, seen = [], set()
            for offset in range(0, 1000, 100):
                page = await client.runs.list(thread, limit=100, offset=offset)
                if not isinstance(page, list):
                    raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
                for run in page:
                    if (
                        not isinstance(run, dict)
                        or run.get("thread_id") != thread
                        or not isinstance(run.get("metadata"), dict)
                        or not isinstance(run.get("run_id"), str)
                        or run["run_id"] in seen
                    ):
                        raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
                    seen.add(run["run_id"])
                    records.append(run)
                accepted = {
                    run["metadata"].get(PLUGIN_ADMISSION_KEY)
                    for run in records
                    if run["metadata"].get(PLUGIN_SCOPE_KEY) == scope.reference
                }
                if (admissions and admissions.issubset(accepted)) or len(page) < 100:
                    break
            else:
                raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
            matched = [
                run
                for run in records
                if run["metadata"].get(PLUGIN_SCOPE_KEY) == scope.reference
            ]
            if not matched:
                return "unverifiable", set()
            confirmed = set()
            for run in records:
                if run.get("status") in {"pending", "running"}:
                    return "retained", set()
                if run.get("status") not in {
                    "success",
                    "error",
                    "timeout",
                    "interrupted",
                }:
                    return "unverifiable", set()
            for run in matched:
                actual = await client.runs.get(thread, run["run_id"])
                if (
                    not isinstance(actual, dict)
                    or actual.get("thread_id") != thread
                    or actual.get("run_id") != run["run_id"]
                    or actual.get("metadata") != run["metadata"]
                    or actual.get("status")
                    not in {"success", "error", "timeout", "interrupted"}
                ):
                    return "unverifiable", set()
                reference = actual["metadata"].get(PLUGIN_ADMISSION_KEY)
                if reference in admissions:
                    confirmed.add(reference)
            if not admissions.issubset(confirmed):
                return "unverifiable", confirmed
            state = await client.threads.get_state(thread)
            if not isinstance(state, dict) or not isinstance(
                state.get("checkpoint"), dict
            ):
                return "unverifiable", confirmed
            if (
                not isinstance(state["checkpoint"].get("checkpoint_id"), str)
                or not state["checkpoint"]["checkpoint_id"]
            ):
                return "unverifiable", confirmed
            for key in ("next", "tasks", "interrupts"):
                if not isinstance(state.get(key), (list, tuple)):
                    return "unverifiable", confirmed
                if state[key]:
                    return "retained", confirmed
            # Preserve the final claim read after official terminal evidence:
            # an attempt may have appeared during those SDK calls.
            return (await unsettled_attempt_status(client)) or "terminal", confirmed

    async def read_pending(self, thread_id: UUID) -> PendingApprovalSnapshot | None:
        payload = await self._get_state(thread_id)
        return self.parse_pending(thread_id, payload)

    @staticmethod
    def parse_pending(thread_id: UUID, payload: object) -> PendingApprovalSnapshot | None:
        if not isinstance(payload, dict):
            _LOGGER.warning("approval state read failed stage=payload")
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
        values = payload.get("values")
        tasks = payload.get("tasks")
        if not isinstance(tasks, list):
            _LOGGER.warning("approval state read failed stage=tasks")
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
            raw_draft = values.get("workspace_draft")
            workspace_draft = (
                None if raw_draft is None else DraftReference.from_storage(raw_draft)
            )
        except (KeyError, ValidationError) as error:
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE") from error
        except ValueError as error:
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE") from error
        if effective.thread_id != thread_id:
            raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE")
        if workspace_draft is not None and (
            effective.workspace_task_id != workspace_draft.task_id
            or effective.logical_run_id != workspace_draft.logical_run_id
            or effective.workspace_overlay_version is None
            or workspace_draft.overlay_version
            not in {
                effective.workspace_overlay_version,
                effective.workspace_overlay_version + 1,
            }
        ):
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
                wire = value.get("value")
                if isinstance(wire, dict) and wire.get("kind") == USER_INPUT_UI:
                    interrupt = UserInputPromptV1.model_validate(wire)
                    if (
                        len(raw_interrupts) != 1 or interrupt.mode != "blocking"
                        or interrupt.threadId != thread_id
                        or interrupt.logicalRunId != effective.logical_run_id
                    ):
                        raise ValueError("invalid question interrupt")
                else:
                    interrupt = ApprovalInterruptPayload.model_validate(wire)
            except ValueError as error:
                raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE") from error
            seen_ids.add(interrupt_id)
            interrupts.append(PendingApprovalInterrupt(interrupt_id, interrupt))
        return PendingApprovalSnapshot(
            thread_id,
            effective,
            tuple(interrupts),
            workspace_draft,
            tuple(values.get("pending_permission_actions") or []),
            tuple(values.get("thread_approval_grants") or []),
            (payload.get("checkpoint") or {}).get("checkpoint_id"),
            tuple(values.get("messages") or []),
            next(iter(writers))
            if len(
                writers := {
                    task.get("name") for task in tasks if task.get("interrupts")
                }
            )
            == 1
            else None,
            tuple(values.get("permission_evaluations") or []),
        )

    async def _get_state(self, thread_id: UUID) -> object:
        timeout = _state_request_timeout()
        for attempt in range(2):
            try:
                async with (
                    httpx.AsyncClient(
                        trust_env=False, follow_redirects=False, timeout=timeout
                    ) as client,
                    client.stream(
                        "GET",
                        f"{self._environment.agent_server_url}/threads/{thread_id}/state",
                        headers={
                            "Authorization": "Bearer "
                            + self._environment.agent_server_runtime_token.get_secret_value()
                        },
                    ) as response,
                ):
                    return await _read_state_response(response)
            except httpx.TimeoutException as error:
                stage = _timeout_stage(error)
                if attempt == 0:
                    _LOGGER.warning("approval state read retry stage=%s", stage)
                    continue
                _LOGGER.warning("approval state read failed stage=%s", stage)
                raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE") from error
            except httpx.HTTPError as error:
                _LOGGER.warning("approval state read failed stage=transport")
                raise ApprovalStateError("APPROVAL_STATE_UNAVAILABLE") from error
        raise AssertionError("unreachable approval state read")


def _timeout_stage(error: httpx.TimeoutException) -> str:
    if isinstance(error, httpx.ConnectTimeout):
        return "connect_timeout"
    if isinstance(error, httpx.ReadTimeout):
        return "read_timeout"
    if isinstance(error, httpx.WriteTimeout):
        return "write_timeout"
    if isinstance(error, httpx.PoolTimeout):
        return "pool_timeout"
    return "other_timeout"


def _state_request_timeout() -> httpx.Timeout:
    # The official state GET is idempotent. A cold graph or transient loopback
    # timeout gets one fresh bounded GET; every other error fails closed.
    return httpx.Timeout(timeout=9.0, connect=2.0, read=6.0, write=3.0)


async def _read_state_response(response: httpx.Response) -> object:
    if response.status_code == 404:
        raise ApprovalStateError("APPROVAL_INTERRUPT_STALE")
    if response.status_code != 200:
        _LOGGER.warning(
            "approval state read failed stage=http status=%s", response.status_code
        )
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
