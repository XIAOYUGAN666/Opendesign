from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import cast
from uuid import UUID

from langgraph_sdk import get_client
from starlette.requests import Request
from starlette.responses import JSONResponse

from src.agent.permission_profile.composition import (
    ApplicationPermissionProfileComposition,
    get_application_permission_profile_composition,
)
from src.agent.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
    PublicPermissionProfileStoreAdapter,
)
from src.agent.permission_profile.service import ApplicationPermissionProfileService
from src.agent.permission_profile.types import (
    ApplicationPermissionProfileSnapshot,
    PermissionProfile,
)
from src.agent.workspace.environment import (
    WorkspaceRuntimeConfigurationError,
    load_permission_profile_control_environment,
)
from src.interfaces.langgraph.route_auth import has_control_access, has_expected_control_host

_MAX_REQUEST_BYTES = 1024


def _process_composition() -> ApplicationPermissionProfileComposition:
    return get_application_permission_profile_composition()


def _error(category: str, status_code: int, *, retryable: bool) -> JSONResponse:
    return JSONResponse(
        {"error": {"category": category, "retryable": retryable}},
        status_code=status_code,
    )


def _authorize(request: Request) -> JSONResponse | None:
    if not has_expected_control_host(request):
        return JSONResponse({"error": "invalid_request"}, status_code=400)
    if not has_control_access(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return None


async def _body(request: Request, expected_keys: set[str]) -> dict[str, object] | None:
    length = request.headers.get("content-length")
    if length is not None and (not length.isdecimal() or int(length) > _MAX_REQUEST_BYTES):
        return None
    try:
        payload = await request.json()
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(payload, dict) or set(payload) != expected_keys:
        return None
    return payload


@asynccontextmanager
async def application_permission_profile_service() -> AsyncIterator[
    ApplicationPermissionProfileService
]:
    environment = load_permission_profile_control_environment(os.environ)
    headers = {
        "authorization": "Bearer " + environment.agent_server_runtime_token.get_secret_value()
    }
    async with get_client(url=environment.agent_server_url, headers=headers) as client:
        repository = PermissionProfileRepository(PublicPermissionProfileStoreAdapter(client))
        yield _process_composition().service(repository)


def _response(snapshot: ApplicationPermissionProfileSnapshot) -> JSONResponse:
    return JSONResponse(snapshot.storage_value())


async def thread_permission_profile(request: Request) -> JSONResponse:
    if (denied := _authorize(request)) is not None:
        return denied
    thread_id: UUID = request.path_params["thread_id"]
    profile: PermissionProfile | None = None
    expected_revision = 0
    if request.method == "PUT":
        payload = await _body(request, {"profile", "expectedRevision"})
        if payload is None:
            return JSONResponse({"error": "invalid_request"}, status_code=422)
        selected, revision = payload["profile"], payload["expectedRevision"]
        if (
            not isinstance(selected, str)
            or selected not in {"ask_user", "auto_review", "full_access"}
            or type(revision) is not int
            or revision < 0
        ):
            return JSONResponse({"error": "invalid_request"}, status_code=422)
        profile = cast(PermissionProfile, selected)
        expected_revision = revision
    try:
        async with application_permission_profile_service() as service:
            if profile is None:
                selection = await service.get_thread_profile(thread_id)
            else:
                selection = await service.set_thread_profile(thread_id, profile, expected_revision)
            return JSONResponse({"record": selection.storage_value()})
    except PermissionProfileError as error:
        if error.category == "PERMISSION_PROFILE_CONFLICT":
            return _error(error.category, 409, retryable=True)
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)
    except WorkspaceRuntimeConfigurationError:
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)


async def get_application_permission_profile(request: Request) -> JSONResponse:
    if (denied := _authorize(request)) is not None:
        return denied
    try:
        async with application_permission_profile_service() as service:
            return _response(await service.get_snapshot())
    except PermissionProfileError as error:
        return _error(error.category, 503, retryable=True)
    except WorkspaceRuntimeConfigurationError:
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)


async def set_application_permission_profile(request: Request) -> JSONResponse:
    if (denied := _authorize(request)) is not None:
        return denied
    payload = await _body(request, {"profile", "expectedRevision"})
    profile = payload.get("profile") if payload is not None else None
    revision = payload.get("expectedRevision") if payload is not None else None
    if (
        not isinstance(profile, str)
        or profile not in {"ask_user", "auto_review", "full_access"}
        or not isinstance(revision, int)
        or isinstance(revision, bool)
        or revision < 1
    ):
        return JSONResponse({"error": "invalid_request"}, status_code=422)
    try:
        async with application_permission_profile_service() as service:
            saved = await service.update(cast(PermissionProfile, profile), revision)
            return _response(ApplicationPermissionProfileSnapshot(record=saved))
    except PermissionProfileError as error:
        if error.category == "PERMISSION_PROFILE_CONFLICT":
            return _error(error.category, 409, retryable=True)
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)
    except WorkspaceRuntimeConfigurationError:
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)


async def reset_application_permission_profile(request: Request) -> JSONResponse:
    if (denied := _authorize(request)) is not None:
        return denied
    payload = await _body(request, {"expectedRevision"})
    revision = payload.get("expectedRevision") if payload is not None else None
    if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
        return JSONResponse({"error": "invalid_request"}, status_code=422)
    try:
        async with application_permission_profile_service() as service:
            saved = await service.reset(revision)
            return _response(ApplicationPermissionProfileSnapshot(record=saved))
    except PermissionProfileError as error:
        if error.category == "PERMISSION_PROFILE_CONFLICT":
            return _error(error.category, 409, retryable=True)
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)
    except WorkspaceRuntimeConfigurationError:
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)
