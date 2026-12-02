from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
from contextvars import ContextVar
from dataclasses import dataclass
from secrets import compare_digest
from typing import Mapping
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from langchain_core.messages import convert_to_messages
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END
from starlette.datastructures import Headers
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from src.agent.tools.user_input_contract import UserInputPromptV1, UserInputResponseV1
from src.interfaces.langgraph.user_input_resume import validate_user_input_resume
from src.agent.approvals.state_client import (
    ApprovalStateClient,
    ApprovalStateError,
    PendingApprovalSnapshot,
)
from src.agent.approvals.grants import (
    ThreadApprovalGrant,
    grant_descriptor_from_storage,
    issue_exact_action_grant,
)
from src.agent.approvals.interrupts import (
    ApprovalInterruptResponse,
    descriptor_hash_for,
)
from src.agent.approvals.middleware import recorded_mcp_preparation_failure
from src.agent.approvals.normalizer import (
    ActionNormalizer,
    action_from_storage,
)
from src.agent.approvals.types import ActionIdentity
from src.interfaces.langgraph.thread_execution_contract import (
    EndTaskRequestV1,
    EndTaskResultV1,
    EndTaskStateV1,
)
from src.agent.runtime.run_config import normalize_run_config
from src.agent.plugins.errors import PluginRuntimeError
from src.agent.plugins.run_scope import resolve_logical_scope
from src.agent.workspace.environment import (
    load_permission_profile_control_environment,
)

_COMMAND_PATH = re.compile(r"^/threads/([^/]+)/(commands|runs(?:/wait|/stream)?)$")
_MAX_BODY_BYTES = 64 * 1024
_MAX_TRACKED_THREADS = 1024
END_WRITE_CONTEXT: ContextVar[UUID | None] = ContextVar("task_end_write", default=None)
_coordinator = None
_LOGGER = logging.getLogger(__name__)


def get_approval_resume_coordinator():
    global _coordinator
    if _coordinator is None:
        _coordinator = ApprovalResumeCoordinator(
            ApprovalStateClient(load_permission_profile_control_environment())
        )
    return _coordinator


def end_blocks_scope_settlement(thread_id):
    return _coordinator is not None and _coordinator.blocks_scope_settlement(thread_id)


def _digest(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def _end_receipt_id(request, effective, call_id):
    return str(
        uuid5(
            NAMESPACE_URL,
            f"task-end:{request.threadId}:{effective.logical_run_id}:{request.checkpointId}:{call_id}",
        )
    )


@dataclass(slots=True)
class _EndIntent:
    request: EndTaskRequestV1
    snapshot: PendingApprovalSnapshot
    patch: dict[str, object]
    checkpoint_id: str
    identities: tuple[ActionIdentity, ...] = ()
    stage: str = "inspect"
    result: str = "ending"
    write_payload: dict[str, object] | None = None


def _messages_survive(expected, current):
    # LangGraph's public state projection and writer read-back can serialize the
    # same message differently. Use the official converter, retaining all
    # message identity/content/tool arguments/reasoning and opaque metadata.
    actual = [
        message.model_dump(mode="json") for message in convert_to_messages(current)
    ]
    return all(
        message.model_dump(mode="json") in actual
        for message in convert_to_messages(expected)
    )


def _verified_receipts(intent, current):
    values = current.get("values") or {}
    messages = values.get("messages") or []
    checks = {
        "context": values.get("effective_run_context")
        == intent.snapshot.effective_run_context.storage_value(),
        "history": _messages_survive(intent.snapshot.messages, messages),
        "receipts": _messages_survive(intent.patch["messages"], messages),
        "pending": not values.get("pending_permission_actions"),
        "permits": not values.get("execution_permits"),
        "grants": values.get("thread_approval_grants", [])
        == list(intent.snapshot.thread_grants),
    }
    if not all(checks.values()):
        _LOGGER.warning("task end read-back mismatch checks=%s", checks)
    return all(checks.values())


def _verified_history(intent, current):
    values = current.get("values") or {}
    return (
        values.get("effective_run_context")
        == intent.snapshot.effective_run_context.storage_value()
        and _messages_survive(intent.snapshot.messages, values.get("messages", []))
        and values.get("thread_approval_grants", [])
        == list(intent.snapshot.thread_grants)
    )


def _terminal(current):
    return all(
        isinstance(current.get(key), (list, tuple)) and not current[key]
        for key in ("next", "tasks", "interrupts")
    )


def _end_group(pending):
    """Only the latest AI group and its current gate-issued identities authorize receipts."""
    effective = pending.effective_run_context
    anchors = [
        i
        for i, message in enumerate(pending.messages)
        if message.get("type") == "ai" and message.get("tool_calls")
    ]
    if not anchors:
        raise ValueError("missing current tool group")
    anchor = anchors[-1]
    calls = pending.messages[anchor]["tool_calls"]
    call_ids = {call["id"] for call in calls}
    public = {
        action.tool_call_id: action
        for interrupt in pending.interrupts
        if not isinstance(interrupt.payload, UserInputPromptV1)
        and not _native_network_interrupt(interrupt.payload)
        for action in interrupt.payload.actions
    }
    if len(call_ids) != len(calls) or not set(public).issubset(call_ids):
        raise ValueError("pending group mismatch")
    identities = []
    pre_dispatch_denials = {}
    for call in calls:
        records = [
            item
            for item in (*pending.pending_actions, *pending.permission_evaluations)
            if isinstance(item.get("identity"), dict)
            and item["identity"].get("toolCallId") == call["id"]
        ]
        if not records:
            reason = recorded_mcp_preparation_failure(call, pending.permission_evaluations)
            if (
                reason is None or call["id"] in public
                or any(item.get("toolCallId") == call["id"] for item in pending.pending_actions)
            ):
                raise ValueError("missing gate identity")
            # No action identity exists before preparation succeeds. This exact
            # checkpointed denial is terminal for dispatch and can be abandoned.
            pre_dispatch_denials[call["id"]] = reason
            continue
        identity = ActionIdentity.from_storage(records[0]["identity"])
        action = action_from_storage(records[0]["action"])
        if (
            any(
                item["identity"] != identity.storage_value()
                or item.get("action") != records[0]["action"]
                for item in records
            )
            or identity.thread_id != str(pending.thread_id)
            or identity.logical_run_id != str(effective.logical_run_id)
            or identity.workspace_id != str(effective.workspace_id)
            or identity.workspace_binding_version != effective.workspace_binding_version
            or identity.permission_profile_revision
            != effective.permission_profile_revision
            or identity.normalized_action_hash != action.normalized_action_hash
            or action.tool_name != call["name"]
            or (
                call["id"] in public
                and public[call["id"]].action_hash != identity.normalized_action_hash
            )
        ):
            raise ValueError("gate identity mismatch")
        registry = None
        if action.kind == "mcp":
            from src.agent.plugins.run_scope import resolve_logical_scope

            scope = resolve_logical_scope(effective.plugin_scope_ref, pending.thread_id)
            if scope.logical_run_id != effective.logical_run_id or action.tool_identity is None:
                raise ValueError("scope mismatch")
            registry = scope.catalog
            prepared_catalog = getattr(registry, "prepared_catalog", None)
            if callable(prepared_catalog):
                registry = prepared_catalog(call)
            entry = registry.tools_by_adapter_name.get(call["name"])
            if entry is None or entry.identity != action.tool_identity:
                raise ValueError("tool identity mismatch")
        normalized = ActionNormalizer().normalize(
            call, mcp_registry=registry
        )
        if normalized.storage_value() != action.storage_value():
            raise ValueError("action arguments mismatch")
        identities.append(identity)
    completed = set()
    for message in pending.messages[anchor + 1 :]:
        if message.get("type") != "tool":
            continue
        tool_call_id = message["tool_call_id"]
        if tool_call_id in pre_dispatch_denials and (
            message.get("status") != "error"
            or message.get("content") != pre_dispatch_denials[tool_call_id]
        ):
            raise ValueError("result conflicts with preparation denial")
        completed.add(tool_call_id)
    return call_ids, tuple(identities), completed


class ApprovalResumeError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class ApprovalResumeClaim:
    thread_id: UUID
    snapshot: PendingApprovalSnapshot
    responses: Mapping[str, ApprovalInterruptResponse | UserInputResponseV1]
    grants: tuple[dict[str, object], ...]


class ApprovalResumeCoordinator:
    """Single-process request serialization atop durable current checkpoint state."""

    def __init__(self, state_client: ApprovalStateClient) -> None:
        self._state_client = state_client
        self._locks: dict[UUID, asyncio.Lock] = {}
        self._claimed: set[tuple[UUID, tuple[str, ...]]] = set()
        self._accepted_resumes: dict[
            tuple[UUID, tuple[str, ...]], tuple[UUID, str | None]
        ] = {}
        self._ending: dict[UUID, _EndIntent] = {}
        self._end_writes: dict[str, tuple[UUID, str, str, str]] = {}

    def is_ending(self, thread_id: UUID) -> bool:
        intent = self._ending.get(thread_id)
        return intent is not None and intent.result != "ended"

    async def read_end_state(self, thread_id: UUID) -> EndTaskStateV1:
        # Reads do not allocate a task/lock or call the graph. End writes use this
        # same lock; a navigation read can only expose the accepted owner state.
        empty = EndTaskStateV1(
            threadId=str(thread_id), result=None, continuation=None
        )
        lock = self._locks.get(thread_id)
        if lock is None:
            return empty
        async with lock:
            intent = self._ending.get(thread_id)
            if intent is None:
                return empty
            return EndTaskStateV1(
                threadId=str(thread_id),
                result=EndTaskResultV1(
                    threadId=str(thread_id),
                    requestId=intent.request.requestId,
                    status=intent.result,
                ),
                continuation=(
                    intent.request.model_copy(deep=True)
                    if intent.result == "ending"
                    else None
                ),
            )

    def blocks_scope_settlement(self, thread_id: UUID) -> bool:
        intent = self._ending.get(thread_id)
        return (
            intent is not None
            and intent.result != "ended"
            and intent.stage != "release"
        )

    async def admit_ordinary(self, thread_id: UUID, handler):
        if thread_id not in self._locks and len(self._locks) >= _MAX_TRACKED_THREADS:
            raise ApprovalResumeError("APPROVAL_STATE_UNAVAILABLE")
        async with self._locks.setdefault(thread_id, asyncio.Lock()):
            if await self.has_pending(thread_id):
                raise ApprovalResumeError("APPROVAL_PENDING")
            return await handler()

    def issue_end_write(self, thread_id, payload):
        intent = self._ending.get(thread_id)
        if (
            intent is None
            or intent.result == "ended"
            or intent.write_payload != payload
            or payload.get("checkpoint_id") != intent.checkpoint_id
        ):
            raise ApprovalResumeError("APPROVAL_RESPONSE_CONFLICT")
        ticket = str(uuid4())
        self._end_writes[ticket] = (
            thread_id,
            intent.checkpoint_id,
            intent.stage,
            _digest(payload),
        )
        return ticket

    def discard_end_write(self, ticket):
        self._end_writes.pop(ticket, None)

    async def consume_end_write(self, ticket, thread_id, payload):
        value = self._end_writes.pop(ticket, None)
        intent = self._ending.get(thread_id)
        if (
            intent is None
            or intent.result == "ended"
            or value is None
            or value
            != (thread_id, intent.checkpoint_id, intent.stage, _digest(payload))
        ):
            return False
        current = await self._state_client._get_state(thread_id)
        return (current.get("checkpoint") or {}).get(
            "checkpoint_id"
        ) == intent.checkpoint_id

    async def end_task(self, request: EndTaskRequestV1) -> EndTaskResultV1:
        from langchain_core.messages import ToolMessage

        thread_id = UUID(request.threadId)
        if thread_id not in self._locks and len(self._locks) >= _MAX_TRACKED_THREADS:
            raise ApprovalResumeError("APPROVAL_STATE_UNAVAILABLE")
        async with self._locks.setdefault(thread_id, asyncio.Lock()):
            intent = self._ending.get(thread_id)
            if intent is not None and intent.request == request:
                if intent.result == "ended":
                    return EndTaskResultV1(
                        threadId=request.threadId,
                        requestId=request.requestId,
                        status="ended",
                    )
            elif intent is not None and intent.result != "ended":
                raise ApprovalResumeError("APPROVAL_RESPONSE_CONFLICT")
            else:
                pending = await self._state_client.read_pending(thread_id)
                if (
                    pending is None
                    or pending.checkpoint_id != request.checkpointId
                    or set(request.interruptIds)
                    != {i.interrupt_id for i in pending.interrupts}
                ):
                    raise ApprovalResumeError("APPROVAL_INTERRUPT_STALE")
                expected = tuple(i.interrupt_id for i in pending.interrupts)
                key = (thread_id, expected)
                if key in self._claimed:
                    accepted = self._accepted_resumes.get(key)
                    try:
                        if (
                            accepted is None
                            or accepted[1] != pending.checkpoint_id
                            or not await self._state_client.resume_failed_before_dispatch(
                                thread_id, accepted[0]
                            )
                        ):
                            raise ValueError("resume not proven terminal")
                        _, identities, completed = _end_group(pending)
                        for identity in identities:
                            attempt = await self._state_client.read_attempt(identity)
                            if identity.tool_call_id in completed:
                                if attempt is None or attempt.state != "completed":
                                    raise ValueError("completed sibling is unverified")
                            elif attempt is not None:
                                raise ValueError("action may have dispatched")
                    except Exception as error:
                        # Keep the claim: never replay Respond or manufacture a
                        # not-executed receipt from missing/unreadable evidence.
                        raise ApprovalResumeError("APPROVAL_RESPONSE_CONFLICT") from error
                effective = pending.effective_run_context
                try:
                    calls, identities, completed = _end_group(pending)
                    if not pending.writer:
                        raise ValueError("missing writer")
                    anchor = max(
                        i
                        for i, message in enumerate(pending.messages)
                        if message.get("type") == "ai" and message.get("tool_calls")
                    )
                    completed_messages = [
                        message
                        for message in pending.messages[anchor + 1 :]
                        if message.get("type") == "tool"
                        and message.get("tool_call_id") in calls
                    ]
                    if any(
                        not isinstance(message.get("id"), str) or not message["id"]
                        for message in completed_messages
                    ):
                        raise ValueError("completed result has no stable identity")
                except (KeyError, PluginRuntimeError, TypeError, ValueError) as error:
                    _LOGGER.warning(
                        "task end retained stage=unverifiable error=%s",
                        type(error).__name__,
                    )
                    intent = _EndIntent(
                        request, pending, {}, request.checkpointId, stage="unverifiable"
                    )
                    self._ending[thread_id] = intent
                    return EndTaskResultV1(
                        threadId=request.threadId,
                        requestId=request.requestId,
                        status="ending",
                    )
                receipts = [
                    ToolMessage(
                        id=_end_receipt_id(request, effective, call),
                        content="User abandoned; not executed",
                        tool_call_id=call,
                        status="error",
                    ).model_dump(mode="json")
                    for call in sorted(calls - completed)
                ]
                # Official get_state includes sibling pending results, but an
                # update at the interrupted writer does not persist them unless
                # included. Original message IDs keep add_messages idempotent.
                intent = _EndIntent(
                    request,
                    pending,
                    {
                        "messages": [*completed_messages, *receipts],
                        "pending_permission_actions": [],
                        "execution_permits": [],
                    },
                    request.checkpointId,
                    identities,
                )
                self._ending[thread_id] = intent
            if intent.stage == "unverifiable":
                return EndTaskResultV1(
                    threadId=request.threadId,
                    requestId=request.requestId,
                    status="ending",
                )
            try:
                current = await self._state_client._get_state(thread_id)
                checkpoint_id = (current.get("checkpoint") or {}).get("checkpoint_id")
                if intent.stage == "inspect":
                    if not await self._state_client.is_quiescent(thread_id):
                        return EndTaskResultV1(
                            threadId=request.threadId,
                            requestId=request.requestId,
                            status="ending",
                        )
                    for identity in intent.identities:
                        attempt = await self._state_client.read_attempt(identity)
                        receipt_ids = {
                            message["tool_call_id"]
                            for message in intent.patch["messages"]
                            if message.get("status") == "error"
                            and message.get("id")
                            == _end_receipt_id(
                                intent.request,
                                intent.snapshot.effective_run_context,
                                message["tool_call_id"],
                            )
                        }
                        if attempt is not None and (
                            attempt.state != "completed"
                            or identity.tool_call_id in receipt_ids
                        ):
                            intent.result = "externalResultUnknown"
                            intent.stage = "unknown-end"
                            break
                    else:
                        intent.stage = "receipts"
                if intent.stage in {"unknown-end", "unknown-done"}:
                    if (current.get("values") or {}).get(
                        "effective_run_context"
                    ) != intent.snapshot.effective_run_context.storage_value():
                        raise ApprovalResumeError("APPROVAL_INTERRUPT_STALE")
                    if checkpoint_id != intent.checkpoint_id:
                        if not _terminal(current):
                            raise ApprovalResumeError("APPROVAL_INTERRUPT_STALE")
                    elif intent.stage == "unknown-end":
                        intent.write_payload = {
                            "values": None,
                            "checkpoint_id": intent.checkpoint_id,
                            "as_node": END,
                        }
                        current = await self._state_client.update_for_end(
                            thread_id, intent.checkpoint_id, None, END
                        )
                    if not _terminal(current) or not _verified_history(intent, current):
                        raise ApprovalResumeError("APPROVAL_STATE_UNAVAILABLE")
                    intent.checkpoint_id = current["checkpoint"]["checkpoint_id"]
                    intent.stage = "unknown-done"
                    intent.result = "externalResultUnknown"
                    return EndTaskResultV1(
                        threadId=request.threadId,
                        requestId=request.requestId,
                        status=intent.result,
                    )
                if checkpoint_id != intent.checkpoint_id:
                    if not checkpoint_id or not _verified_receipts(intent, current):
                        raise ApprovalResumeError("APPROVAL_INTERRUPT_STALE")
                    if intent.stage == "receipts":
                        intent.stage = "end"
                    elif intent.stage == "end" and _terminal(current):
                        intent.stage = "settle"
                    else:
                        raise ApprovalResumeError("APPROVAL_INTERRUPT_STALE")
                    intent.checkpoint_id = checkpoint_id
                if intent.result == "externalResultUnknown":
                    return EndTaskResultV1(
                        threadId=request.threadId,
                        requestId=request.requestId,
                        status=intent.result,
                    )
                if intent.stage == "receipts":
                    intent.write_payload = {
                        "values": intent.patch,
                        "checkpoint_id": intent.checkpoint_id,
                        "as_node": intent.snapshot.writer,
                    }
                    current = await self._state_client.update_for_end(
                        thread_id,
                        intent.checkpoint_id,
                        intent.patch,
                        intent.snapshot.writer,
                    )
                    if not _verified_receipts(intent, current):
                        raise ApprovalResumeError("APPROVAL_STATE_UNAVAILABLE")
                    intent.checkpoint_id = current["checkpoint"]["checkpoint_id"]
                    intent.stage = "end"
                if intent.stage == "end":
                    intent.write_payload = {
                        "values": None,
                        "checkpoint_id": intent.checkpoint_id,
                        "as_node": END,
                    }
                    current = await self._state_client.update_for_end(
                        thread_id, intent.checkpoint_id, None, END
                    )
                    if not _terminal(current) or not _verified_receipts(
                        intent, current
                    ):
                        raise ApprovalResumeError("APPROVAL_STATE_UNAVAILABLE")
                    intent.checkpoint_id = current["checkpoint"]["checkpoint_id"]
                    intent.stage = "settle"
                if intent.stage in {"settle", "release"}:
                    if intent.stage == "settle":
                        from src.agent.execution.session import close_native_run

                        await close_native_run(intent.snapshot.effective_run_context)
                    intent.stage = "release"
                    from src.agent.plugins.run_scope import (
                        settle_existing_scopes,
                    )

                    await settle_existing_scopes(thread_id)
                    reference = intent.snapshot.effective_run_context.plugin_scope_ref
                    if reference:
                        from src.agent.plugins.composition import (
                            get_plugin_runtime_composition,
                        )

                        if reference in get_plugin_runtime_composition().logical_scopes:
                            return EndTaskResultV1(
                                threadId=request.threadId,
                                requestId=request.requestId,
                                status="ending",
                            )
                    intent.result = "ended"
                    intent.stage = "done"
            except Exception as error:  # noqa: BLE001 - partial external success must retain the server-held intent.
                # Partial SDK/owner success is retained, never released in finally.
                _LOGGER.warning(
                    "task end retained stage=%s error=%s",
                    intent.stage,
                    type(error).__name__,
                )
                intent.result = "ending"
            finally:
                intent.write_payload = None
            return EndTaskResultV1(
                threadId=request.threadId,
                requestId=request.requestId,
                status=intent.result,
            )

    async def validate_and_claim(
        self, thread_id: UUID, responses: Mapping[str, ApprovalInterruptResponse | UserInputResponseV1], *, pending_reader=None
    ) -> ApprovalResumeClaim:
        if thread_id not in self._locks and len(self._locks) >= _MAX_TRACKED_THREADS:
            raise ApprovalResumeError("APPROVAL_STATE_UNAVAILABLE")
        lock = self._locks.setdefault(thread_id, asyncio.Lock())
        async with lock:
            if self.is_ending(thread_id):
                raise ApprovalResumeError("APPROVAL_RESPONSE_CONFLICT")
            try:
                reader = pending_reader or self._state_client.read_pending
                snapshot = await reader(thread_id)
            except ApprovalStateError as error:
                raise ApprovalResumeError(error.category) from error
            if snapshot is None:
                self._claimed = {
                    entry for entry in self._claimed if entry[0] != thread_id
                }
                self._accepted_resumes = {
                    key: value for key, value in self._accepted_resumes.items()
                    if key in self._claimed
                }
                raise ApprovalResumeError("APPROVAL_INTERRUPT_STALE")
            expected = tuple(
                interrupt.interrupt_id for interrupt in snapshot.interrupts
            )
            self._claimed = {
                entry
                for entry in self._claimed
                if entry[0] != thread_id or entry[1] == expected
            }
            self._accepted_resumes = {
                key: value for key, value in self._accepted_resumes.items()
                if key in self._claimed
            }
            if set(responses) != set(expected) or len(responses) != len(expected):
                raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
            grants = list(snapshot.thread_grants)
            for interrupt in snapshot.interrupts:
                response = responses.get(interrupt.interrupt_id)
                if response is None:
                    raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
                if isinstance(interrupt.payload, UserInputPromptV1):
                    if not isinstance(response, UserInputResponseV1):
                        raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
                    validate_user_input_resume(interrupt.payload, response)
                    continue
                if not isinstance(response, ApprovalInterruptResponse) or len(response.decisions) != len(interrupt.payload.actions):
                    raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
                requested = set(response.grant_requests)
                allowed_grants = set()
                for decision, action in zip(
                    response.decisions, interrupt.payload.actions, strict=True
                ):
                    if (
                        decision["type"] == "approve"
                        and "once" not in action.allowed_options
                    ):
                        raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
                    if action.tool_call_id not in requested:
                        continue
                    if (
                        decision["type"] != "approve"
                        or "thread" not in action.allowed_options
                    ):
                        raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
                    try:
                        matches = [
                            item
                            for item in snapshot.pending_actions
                            if item.get("toolCallId") == action.tool_call_id
                        ]
                        if len(matches) != 1:
                            raise ValueError("missing pending authority")
                        pending = matches[0]
                        identity = ActionIdentity.from_storage(pending["identity"])
                        normalized = action_from_storage(pending["action"])
                        descriptor = grant_descriptor_from_storage(
                            pending["grantDescriptor"]
                        )
                        effective = snapshot.effective_run_context
                        if (
                            identity.thread_id != str(thread_id)
                            or identity.logical_run_id != str(effective.logical_run_id)
                            or identity.workspace_id != str(effective.workspace_id)
                            or identity.workspace_binding_version
                            != effective.workspace_binding_version
                            or identity.permission_profile_revision
                            != effective.permission_profile_revision
                            or identity.normalized_action_hash != action.action_hash
                            or normalized.normalized_action_hash != action.action_hash
                            or action.grant_descriptor is None
                            or descriptor_hash_for(descriptor)
                            != action.grant_descriptor.descriptor_hash
                        ):
                            raise ValueError("pending authority mismatch")
                        grant = issue_exact_action_grant(
                            source_interrupt_id=interrupt.interrupt_id,
                            action=normalized,
                            effective=effective,
                            descriptor=descriptor,
                        )
                        if not any(
                            ThreadApprovalGrant.from_storage(item).source_interrupt_id
                            == interrupt.interrupt_id
                            and descriptor_hash_for(
                                ThreadApprovalGrant.from_storage(item).descriptor
                            )
                            == descriptor_hash_for(descriptor)
                            for item in grants
                        ):
                            grants.append(grant.storage_value())
                    except (KeyError, TypeError, ValueError) as error:
                        raise ApprovalResumeError(
                            "APPROVAL_RESPONSE_INVALID"
                        ) from error
                    allowed_grants.add(action.tool_call_id)
                if requested != allowed_grants:
                    raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
            key = (thread_id, expected)
            if key in self._claimed:
                raise ApprovalResumeError("APPROVAL_RESPONSE_CONFLICT")
            self._claimed.add(key)
            return ApprovalResumeClaim(
                thread_id, snapshot, dict(responses), tuple(grants)
            )

    async def bind_accepted_resume(self, claim: ApprovalResumeClaim, location: str | None) -> None:
        # Official durable Run creation supplies this exact relative resource
        # location. A command id, arbitrary URL, or absent location is no proof.
        prefix = f"/threads/{claim.thread_id}/runs/"
        if not isinstance(location, str) or not location.startswith(prefix):
            return
        value = location.removeprefix(prefix)
        try:
            run_id = UUID(value)
        except ValueError:
            return
        if value != str(run_id):
            return
        async with self._locks.setdefault(claim.thread_id, asyncio.Lock()):
            key = (claim.thread_id, tuple(i.interrupt_id for i in claim.snapshot.interrupts))
            if key in self._claimed and not self.is_ending(claim.thread_id):
                self._accepted_resumes[key] = (run_id, claim.snapshot.checkpoint_id)

    async def release_rejected(self, claim: ApprovalResumeClaim) -> None:
        lock = self._locks.setdefault(claim.thread_id, asyncio.Lock())
        async with lock:
            key = (
                claim.thread_id,
                tuple(item.interrupt_id for item in claim.snapshot.interrupts),
            )
            self._claimed.discard(key)
            self._accepted_resumes.pop(key, None)

    async def has_pending(self, thread_id: UUID) -> bool:
        if self.is_ending(thread_id):
            return True
        try:
            snapshot = await self._state_client.read_pending(thread_id)
        except ApprovalStateError as error:
            raise ApprovalResumeError(error.category) from error
        return snapshot is not None


class ApprovalResumeMiddleware(BaseHTTPMiddleware):
    def __init__(
        self, app, *, coordinator: ApprovalResumeCoordinator | None = None
    ) -> None:
        super().__init__(app)
        self._coordinator = coordinator or get_approval_resume_coordinator()

    async def _ordinary(self, thread_id, request, call_next):
        try:
            return await self._coordinator.admit_ordinary(
                thread_id, lambda: call_next(request)
            )
        except ApprovalResumeError as error:
            return _error(
                error.category,
                409
                if error.category == "APPROVAL_PENDING"
                else _status_for(error.category),
            )

    async def __call__(self, scope, receive, send) -> None:
        from src.agent.subagents.collaboration.service import is_child_loopback

        if is_child_loopback(scope):
            await self.app(scope, receive, send)
            return
        if (
            scope["type"] != "http"
            or scope.get("method") != "POST"
            or _COMMAND_PATH.fullmatch(scope.get("path", "")) is None
        ):
            await super().__call__(scope, receive, send)
            return
        if not _is_ui_authorization(Headers(scope=scope).get("authorization")):
            await _error("FORBIDDEN", 403)(scope, receive, send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > _MAX_BODY_BYTES:
                await _error("APPROVAL_RESPONSE_INVALID", 422)(scope, receive, send)
                return
            if not message.get("more_body", False):
                break
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await super().__call__(scope, replay, send)

    async def dispatch(self, request: Request, call_next) -> Response:
        match = _COMMAND_PATH.fullmatch(request.url.path)
        if request.method != "POST" or match is None:
            return await call_next(request)
        if not _is_ui_authorization(request.headers.get("authorization")):
            return _error("FORBIDDEN", 403)
        try:
            thread_id = UUID(match.group(1))
        except ValueError:
            return _error("APPROVAL_RESPONSE_INVALID", 400)
        body = await _read_body(request)
        if body is None:
            return _error("APPROVAL_RESPONSE_INVALID", 422)
        is_protocol_command = match.group(2) == "commands"
        resume_raise_error = None
        protocol_params = body.get("params")
        try:
            resume_config = normalize_run_config(
                protocol_params.get("config")
                if is_protocol_command and isinstance(protocol_params, dict)
                else body.get("config")
                if not is_protocol_command
                else None
            )
        except ValueError:
            return _error("INVALID_RUN_CONFIG", 422)
        run_body = (
            body.get("params")
            if is_protocol_command and body.get("method") == "run.start"
            else body
        )
        if (
            is_protocol_command
            and body.get("method") == "run.start"
            and isinstance(run_body, dict)
            and "command" in run_body
        ):
            return _error("APPROVAL_RESPONSE_INVALID", 422)
        if isinstance(run_body, dict) and "input" in run_body:
            run_input = run_body["input"]
            if not isinstance(run_input, dict) or set(run_input) - {"messages"}:
                return _error("APPROVAL_RESPONSE_INVALID", 422)
        if not is_protocol_command:
            # Standard runs remain supported for ordinary input; pending approval
            # responses must cross the same current-state validation as commands.
            if "command" in body:
                try:
                    resume_raise_error = body.get("raise_error")
                    body = _official_resume_command(body)
                except ValueError:
                    return _error("APPROVAL_RESPONSE_INVALID", 422)
            else:
                return await self._ordinary(thread_id, request, call_next)
        method = body.get("method")
        if method == "run.start":
            return await self._ordinary(thread_id, request, call_next)
        if method != "input.respond":
            return await self._ordinary(thread_id, request, call_next)
        try:
            responses = _responses_from_command(body)
            claim = await self._coordinator.validate_and_claim(thread_id, responses)
        except ApprovalResumeError as error:
            return _error(error.category, _status_for(error.category))
        except ValueError:
            return _error("APPROVAL_RESPONSE_INVALID", 422)
        command_id = body["id"] if is_protocol_command else None
        _rewrite_resume_as_sync_run(
            request, claim, resume_config, raise_error=resume_raise_error
        )
        response = await call_next(request)
        if response.status_code >= 400:
            await self._coordinator.release_rejected(claim)
            return response
        await self._coordinator.bind_accepted_resume(
            claim, response.headers.get("content-location")
        )
        if not is_protocol_command:
            return response
        async for _ in response.body_iterator:
            pass
        return JSONResponse(
            {
                "type": "success",
                "id": command_id,
                "result": {},
                "meta": {},
            }
        )


def _is_ui_authorization(value: str | None) -> bool:
    token = os.environ.get("AGENT_SERVER_UI_TOKEN", "")
    return bool(
        token and isinstance(value, str) and compare_digest(value, "Bearer " + token)
    )


async def _read_body(request: Request) -> dict[str, object] | None:
    declared = request.headers.get("content-length")
    try:
        if declared is not None and (
            int(declared) < 0 or int(declared) > _MAX_BODY_BYTES
        ):
            return None
    except ValueError:
        return None
    raw = await request.body()
    if len(raw) > _MAX_BODY_BYTES:
        return None
    try:
        value = json.loads(raw)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _responses_from_command(
    body: Mapping[str, object],
) -> dict[str, ApprovalInterruptResponse | UserInputResponseV1]:
    if set(body) != {"id", "method", "params"} or type(body.get("id")) is not int:
        raise ValueError("invalid command")
    params = body.get("params")
    if not isinstance(params, dict):
        raise ValueError("invalid command")
    # config is an optional official InputRespondParams field; the caller
    # validates it separately and carries it to the durable resume request.
    params = {key: value for key, value in params.items() if key != "config"}
    if set(params) == {"namespace", "interrupt_id", "response"}:
        return _one_response(params)
    if set(params) != {"responses"} or not isinstance(params["responses"], list):
        raise ValueError("invalid command")
    responses: dict[str, ApprovalInterruptResponse | UserInputResponseV1] = {}
    for value in params["responses"]:
        if not isinstance(value, dict):
            raise ValueError("invalid command")
        parsed = _one_response(value)
        if set(parsed) & set(responses):
            raise ValueError("invalid command")
        responses.update(parsed)
    if not responses:
        raise ValueError("invalid command")
    return responses


def _one_response(value: Mapping[str, object]) -> dict[str, ApprovalInterruptResponse | UserInputResponseV1]:
    if (
        set(value) != {"namespace", "interrupt_id", "response"}
        or value.get("namespace") != []
    ):
        raise ValueError("invalid command")
    interrupt_id = value.get("interrupt_id")
    if not isinstance(interrupt_id, str):
        raise ValueError("invalid command")
    raw = value.get("response")
    response = (UserInputResponseV1.model_validate(raw) if isinstance(raw, dict) and "requestId" in raw
                else ApprovalInterruptResponse.model_validate(raw))
    return {interrupt_id: response}


def _native_network_interrupt(payload):
    from src.agent.execution.approval import NETWORK_APPROVAL_NAME

    return len(payload.action_requests) == 1 and payload.action_requests[0]["name"] == NETWORK_APPROVAL_NAME


def _rewrite_resume_as_sync_run(
    request: Request,
    claim: ApprovalResumeClaim,
    config: RunnableConfig,
    *,
    raise_error: bool | None = None,
) -> None:
    """Route validated protocol resumes through the durable run-create contract."""
    path = request.url.path
    if path.endswith("/commands"):
        path = path.removesuffix("/commands") + "/runs"
    reference = claim.snapshot.effective_run_context.plugin_scope_ref
    context = None
    if reference:
        try:
            scope = resolve_logical_scope(reference, claim.thread_id)
            context = scope.runtime_context
        except PluginRuntimeError:
            context = claim.snapshot.effective_run_context.native_resume_context
    config = normalize_run_config(config)
    if context is not None:
        # The official Runs endpoint copies configurable into context. It
        # rejects requests carrying both when the stream marker is present.
        config["configurable"] = {
            **config.get("configurable", {}),
            **context.model_dump(),
        }
    native_responses = {
        item.interrupt_id: item.payload.actions[0].action_hash
        for item in claim.snapshot.interrupts
        if not isinstance(item.payload, UserInputPromptV1) and _native_network_interrupt(item.payload)
    }
    encoded = json.dumps(
        {
            "assistant_id": "agent",
            "command": {
                "resume": {
                    interrupt_id: (response.model_dump(mode="json") if isinstance(response, UserInputResponseV1)
                                   else {**response.official_response(),
                                         **({"network_action_hash": native_responses[interrupt_id]} if interrupt_id in native_responses else {})})
                    for interrupt_id, response in claim.responses.items()
                },
                **({"update": {"thread_approval_grants": list(claim.grants)}}
                   if all(isinstance(value, ApprovalInterruptResponse) for value in claim.responses.values())
                   else {}),
            },
            "durability": "sync",
            "config": config,
            **({"raise_error": raise_error} if raise_error is not None else {}),
        },
        separators=(",", ":"),
    ).encode("utf-8")
    request.scope["path"] = path
    request.scope["raw_path"] = path.encode("ascii")
    request.scope["query_string"] = b""
    request.scope["headers"] = [
        (name, value)
        for name, value in request.scope["headers"]
        if name.lower() != b"content-length"
    ] + [(b"content-length", str(len(encoded)).encode("ascii"))]
    # BaseHTTPMiddleware's downstream receive wrapper replays this cached body.
    request._body = encoded


def _status_for(category: str) -> int:
    if category == "APPROVAL_RESPONSE_INVALID":
        return 422
    return (
        409
        if category in {"APPROVAL_INTERRUPT_STALE", "APPROVAL_RESPONSE_CONFLICT"}
        else 503
    )


def _official_resume_command(body: Mapping[str, object]) -> dict[str, object]:
    if set(body) - {
        "assistant_id", "command", "durability", "stream_mode", "config", "raise_error"
    }:
        raise ValueError("invalid resume")
    if "raise_error" in body and type(body["raise_error"]) is not bool:
        raise ValueError("invalid resume")
    if body.get("assistant_id") != "agent" or body.get("durability", "sync") != "sync":
        raise ValueError("invalid resume")
    command = body.get("command")
    if not isinstance(command, dict) or set(command) != {"resume"}:
        raise ValueError("invalid resume")
    resume = command["resume"]
    if not isinstance(resume, dict) or not resume:
        raise ValueError("invalid resume")
    return {
        "id": 0,
        "method": "input.respond",
        "params": {
            "responses": [
                {"namespace": [], "interrupt_id": key, "response": value}
                for key, value in resume.items()
            ]
        },
    }


def _error(category: str, status_code: int) -> JSONResponse:
    return JSONResponse({"error": {"category": category}}, status_code=status_code)
