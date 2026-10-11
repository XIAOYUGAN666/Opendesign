from __future__ import annotations

import asyncio
import json
import os
import re
from dataclasses import dataclass
from secrets import compare_digest
from typing import Mapping
from uuid import UUID

from starlette.datastructures import Headers
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from langchain_core.runnables import RunnableConfig

from app.agent.run_config import normalize_run_config

from app.agent.approval_state import (
    ApprovalStateClient,
    ApprovalStateError,
    PendingApprovalSnapshot,
)
from app.agent.params.middleware.approval.interrupts import (
    ApprovalInterruptResponse,
    descriptor_hash_for,
)
from app.agent.params.middleware.approval.grants import (
    grant_descriptor_from_storage,
    issue_exact_action_grant,
    ThreadApprovalGrant,
)
from app.agent.params.middleware.approval.normalizer import action_from_storage
from app.agent.params.middleware.approval.types import ActionIdentity
from app.workspace_runtime.environment import load_permission_profile_control_environment

_COMMAND_PATH = re.compile(r"^/threads/([^/]+)/(commands|runs(?:/wait|/stream)?)$")
_MAX_BODY_BYTES = 64 * 1024
_MAX_TRACKED_THREADS = 1024


class ApprovalResumeError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class ApprovalResumeClaim:
    thread_id: UUID
    snapshot: PendingApprovalSnapshot
    responses: Mapping[str, ApprovalInterruptResponse]
    grants: tuple[dict[str, object], ...]


class ApprovalResumeCoordinator:
    """Single-process request serialization atop durable current checkpoint state."""

    def __init__(self, state_client: ApprovalStateClient) -> None:
        self._state_client = state_client
        self._locks: dict[UUID, asyncio.Lock] = {}
        self._claimed: set[tuple[UUID, tuple[str, ...]]] = set()

    async def validate_and_claim(
        self, thread_id: UUID, responses: Mapping[str, ApprovalInterruptResponse]
    ) -> ApprovalResumeClaim:
        if thread_id not in self._locks and len(self._locks) >= _MAX_TRACKED_THREADS:
            raise ApprovalResumeError("APPROVAL_STATE_UNAVAILABLE")
        lock = self._locks.setdefault(thread_id, asyncio.Lock())
        async with lock:
            try:
                snapshot = await self._state_client.read_pending(thread_id)
            except ApprovalStateError as error:
                raise ApprovalResumeError(error.category) from error
            if snapshot is None:
                self._claimed = {
                    entry for entry in self._claimed if entry[0] != thread_id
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
            if set(responses) != set(expected) or len(responses) != len(expected):
                raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
            grants = list(snapshot.thread_grants)
            for interrupt in snapshot.interrupts:
                response = responses.get(interrupt.interrupt_id)
                if response is None:
                    raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
                if len(response.decisions) != len(interrupt.payload.actions):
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

    async def release_rejected(self, claim: ApprovalResumeClaim) -> None:
        lock = self._locks.setdefault(claim.thread_id, asyncio.Lock())
        async with lock:
            key = (
                claim.thread_id,
                tuple(item.interrupt_id for item in claim.snapshot.interrupts),
            )
            self._claimed.discard(key)

    async def has_pending(self, thread_id: UUID) -> bool:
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
        self._coordinator = coordinator or ApprovalResumeCoordinator(
            ApprovalStateClient(load_permission_profile_control_environment())
        )

    async def __call__(self, scope, receive, send) -> None:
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
        protocol_params = body.get("params")
        try:
            resume_config = normalize_run_config(
                protocol_params.get("config") if is_protocol_command and isinstance(protocol_params, dict)
                else body.get("config") if not is_protocol_command else None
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
                    body = _official_resume_command(body)
                except ValueError:
                    return _error("APPROVAL_RESPONSE_INVALID", 422)
            else:
                try:
                    if await self._coordinator.has_pending(thread_id):
                        return _error("APPROVAL_PENDING", 409)
                except ApprovalResumeError as error:
                    return _error(error.category, _status_for(error.category))
                return await call_next(request)
        method = body.get("method")
        if method == "run.start":
            try:
                if await self._coordinator.has_pending(thread_id):
                    return _error("APPROVAL_PENDING", 409)
            except ApprovalResumeError as error:
                return _error(error.category, _status_for(error.category))
            return await call_next(request)
        if method != "input.respond":
            try:
                if await self._coordinator.has_pending(thread_id):
                    return _error("APPROVAL_PENDING", 409)
            except ApprovalResumeError as error:
                return _error(error.category, _status_for(error.category))
            return await call_next(request)
        try:
            responses = _responses_from_command(body)
            claim = await self._coordinator.validate_and_claim(thread_id, responses)
        except ApprovalResumeError as error:
            return _error(error.category, _status_for(error.category))
        except ValueError:
            return _error("APPROVAL_RESPONSE_INVALID", 422)
        command_id = body["id"] if is_protocol_command else None
        _rewrite_resume_as_sync_run(request, claim, resume_config)
        response = await call_next(request)
        if response.status_code >= 400:
            await self._coordinator.release_rejected(claim)
            return response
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
) -> dict[str, ApprovalInterruptResponse]:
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
    responses: dict[str, ApprovalInterruptResponse] = {}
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


def _one_response(value: Mapping[str, object]) -> dict[str, ApprovalInterruptResponse]:
    if (
        set(value) != {"namespace", "interrupt_id", "response"}
        or value.get("namespace") != []
    ):
        raise ValueError("invalid command")
    interrupt_id = value.get("interrupt_id")
    if not isinstance(interrupt_id, str):
        raise ValueError("invalid command")
    response = ApprovalInterruptResponse.model_validate(value.get("response"))
    return {interrupt_id: response}


def _rewrite_resume_as_sync_run(
    request: Request, claim: ApprovalResumeClaim, config: RunnableConfig
) -> None:
    """Route validated protocol resumes through the durable run-create contract."""
    path = request.url.path
    if path.endswith("/commands"):
        path = path.removesuffix("/commands") + "/runs"
    encoded = json.dumps(
        {
            "assistant_id": "agent",
            "command": {
                "resume": {
                    interrupt_id: response.official_response()
                    for interrupt_id, response in claim.responses.items()
                },
                "update": {"thread_approval_grants": list(claim.grants)},
            },
            "durability": "sync",
            "config": normalize_run_config(config),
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
    if set(body) - {"assistant_id", "command", "durability", "stream_mode", "config"}:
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
