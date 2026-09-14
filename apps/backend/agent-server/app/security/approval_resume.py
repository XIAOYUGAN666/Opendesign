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

from app.agent.approval_state import (
    ApprovalStateClient,
    ApprovalStateError,
    PendingApprovalSnapshot,
)
from app.agent.params.middleware.approval.interrupts import ApprovalInterruptResponse
from app.project_runtime.environment import load_permission_profile_control_environment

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
            for interrupt in snapshot.interrupts:
                response = responses.get(interrupt.interrupt_id)
                if response is None or response.interrupt_id != interrupt.interrupt_id:
                    raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
                if len(response.decisions) != len(interrupt.payload.actions):
                    raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
                for decision, action in zip(
                    response.decisions, interrupt.payload.actions, strict=True
                ):
                    if (
                        decision.tool_call_id != action.tool_call_id
                        or decision.option_id not in action.allowed_options
                    ):
                        raise ApprovalResumeError("APPROVAL_RESPONSE_INVALID")
            key = (thread_id, expected)
            if key in self._claimed:
                raise ApprovalResumeError("APPROVAL_RESPONSE_CONFLICT")
            self._claimed.add(key)
            return ApprovalResumeClaim(thread_id, snapshot, dict(responses))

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
        if not is_protocol_command:
            # Standard runs remain supported for ordinary input; pending approval
            # responses must cross the same current-state validation as commands.
            if "command" in body:
                try:
                    body = _legacy_resume_command(body)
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
        if is_protocol_command:
            assert type(command_id) is int
            _rewrite_protocol_resume_as_sync_run(request, responses)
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
    if response.interrupt_id != interrupt_id:
        raise ValueError("invalid command")
    return {interrupt_id: response}


def _rewrite_protocol_resume_as_sync_run(
    request: Request, responses: Mapping[str, ApprovalInterruptResponse]
) -> None:
    """Route validated protocol resumes through the durable run-create contract."""
    path = request.url.path.removesuffix("/commands") + "/runs"
    encoded = json.dumps(
        {
            "assistant_id": "agent",
            "command": {
                "resume": {
                    interrupt_id: response.model_dump(mode="json")
                    for interrupt_id, response in responses.items()
                }
            },
            "durability": "sync",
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


def _legacy_resume_command(body: Mapping[str, object]) -> dict[str, object]:
    if set(body) - {"assistant_id", "command", "durability", "stream_mode"}:
        raise ValueError("invalid resume")
    if body.get("assistant_id") != "agent" or body.get("durability", "sync") != "sync":
        raise ValueError("invalid resume")
    command = body.get("command")
    if not isinstance(command, dict) or set(command) != {"resume"}:
        raise ValueError("invalid resume")
    resume = command["resume"]
    if not isinstance(resume, dict) or not resume:
        raise ValueError("invalid resume")
    if set(resume) == {"interrupt_id", "decisions"}:
        if not isinstance(resume["interrupt_id"], str):
            raise ValueError("invalid resume")
        resume = {resume["interrupt_id"]: resume}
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
