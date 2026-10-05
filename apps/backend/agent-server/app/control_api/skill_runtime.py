"""Fixed loopback skill snapshot and activation control surface."""

from __future__ import annotations

import json
import re
import asyncio

from pydantic import ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from app.agent.params.skills.registry import (
    SkillActivationUpdateV1, SkillHostSnapshotV1, SkillRuntimeError,
    SkillRuntimeRegistry,
)
from app.control_api.auth import has_expected_control_host, has_skill_role


def _authorize(request: Request, role: str) -> JSONResponse | None:
    if (not has_expected_control_host(request) or request.url.query
            or len(request.headers.getlist("host")) != 1
            or len(request.headers.getlist("authorization")) != 1):
        return JSONResponse({"error": {"category": "invalidRequest"}}, status_code=400)
    if not has_skill_role(request, role):
        return JSONResponse({"error": {"category": "forbidden"}}, status_code=403)
    return None


def _registry(request: Request) -> SkillRuntimeRegistry:
    registry = getattr(request.app.state, "skill_runtime", None)
    if not isinstance(registry, SkillRuntimeRegistry):
        raise SkillRuntimeError("unavailable")
    return registry


def _error(error: SkillRuntimeError) -> JSONResponse:
    status = (413 if error.category == "requestTooLarge"
              else 422 if error.category == "invalidRequest"
              else 503 if error.category == "unavailable"
              else 409)
    return JSONResponse({"error": {"category": error.category}}, status_code=status)


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


async def _body(request: Request, model, limit: int):
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > limit:
            raise SkillRuntimeError("requestTooLarge")
        payload.extend(chunk)
    try:
        return model.model_validate(json.loads(payload.decode("utf-8"), object_pairs_hook=_pairs))
    except (UnicodeDecodeError, ValueError, ValidationError):
        raise SkillRuntimeError("invalidRequest") from None


async def host_snapshot(request: Request) -> JSONResponse:
    if (denied := _authorize(request, "host")) is not None:
        return denied
    try:
        value = await _body(request, SkillHostSnapshotV1, 12 * 1024 * 1024)
        return JSONResponse(await asyncio.to_thread(_registry(request).publish, value))
    except SkillRuntimeError as error:
        return _error(error)


async def status(request: Request) -> JSONResponse:
    if (denied := _authorize(request, "ui")) is not None:
        return denied
    try:
        return JSONResponse(await asyncio.to_thread(_registry(request).status))
    except SkillRuntimeError as error:
        return _error(error)


async def activation(request: Request) -> JSONResponse:
    if (denied := _authorize(request, "ui")) is not None:
        return denied
    try:
        skill_id = request.path_params.get("skill_id", "")
        if re.fullmatch(r"[a-z][a-z0-9-]{0,63}", skill_id) is None:
            raise SkillRuntimeError("invalidRequest")
        value = await _body(request, SkillActivationUpdateV1, 65536)
        return JSONResponse(await asyncio.to_thread(
            _registry(request).activate, skill_id, value.expected_revision, value.enabled,
        ))
    except SkillRuntimeError as error:
        return _error(error)


routes = [
    Route("/skill-runtime/host-snapshot", host_snapshot, methods=["PUT"]),
    Route("/skill-runtime/status", status, methods=["GET"]),
    Route("/skill-runtime/skills/{skill_id}/activation", activation, methods=["PUT"]),
]
