from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncIterator, Literal

from langgraph_sdk import get_client
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.control_api.auth import has_control_access, has_expected_control_host
from app.permission_profile.composition import (
    ApplicationPermissionProfileComposition,
    get_application_permission_profile_composition,
)
from app.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
    PublicPermissionProfileStoreAdapter,
)
from app.permission_profile.service import ApplicationPermissionProfileService
from app.permission_profile.types import ApplicationPermissionProfile, PermissionProfile
from app.project_runtime.api_server_client import ApiServerProjectClient
from app.project_runtime.environment import load_project_control_environment
from app.project_runtime.permission_transition import ProjectRuntimeProfileTransitionPort
from app.project_runtime.sandbox.lifecycle import ProjectSandboxLifecycle
from app.project_runtime.sandbox.repository import (
    PublicSandboxStoreAdapter,
    SandboxStoreRepository,
)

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
async def _service() -> AsyncIterator[ApplicationPermissionProfileService]:
    environment = load_project_control_environment(os.environ)
    headers = {
        "authorization": "Bearer "
        + environment.agent_server_runtime_token.get_secret_value()
    }
    async with get_client(url=environment.agent_server_url, headers=headers) as client:
        repository = PermissionProfileRepository(PublicPermissionProfileStoreAdapter(client))
        sandbox_repository = SandboxStoreRepository(PublicSandboxStoreAdapter(client.store))
        lifecycle = ProjectSandboxLifecycle(
            repository=sandbox_repository,
            has_e2b_credential=bool(os.environ.get("E2B_API_KEY", "")),
        )
        transition_port = ProjectRuntimeProfileTransitionPort(
            api=ApiServerProjectClient(environment),
            repository=sandbox_repository,
            lifecycle=lifecycle,
        )
        yield _process_composition().service(repository, transition_port)


def _response(snapshot: object) -> JSONResponse:
    return JSONResponse(snapshot.storage_value())


async def get_application_permission_profile(request: Request) -> JSONResponse:
    if (denied := _authorize(request)) is not None:
        return denied
    try:
        async with _service() as service:
            return _response(await service.get_snapshot())
    except PermissionProfileError as error:
        return _error(error.category, 503, retryable=True)
    except Exception:
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)


async def set_application_permission_profile(request: Request) -> JSONResponse:
    if (denied := _authorize(request)) is not None:
        return denied
    payload = await _body(request, {"profile", "expectedRevision"})
    profile = payload.get("profile") if payload is not None else None
    revision = payload.get("expectedRevision") if payload is not None else None
    if profile not in {"ask_user", "auto_review", "full_access"} or not isinstance(
        revision, int
    ) or isinstance(revision, bool) or revision < 1:
        return JSONResponse({"error": "invalid_request"}, status_code=422)
    try:
        async with _service() as service:
            await service.update(profile, revision)
            return _response(await service.get_snapshot())
    except PermissionProfileError as error:
        if error.category == "PERMISSION_PROFILE_CONFLICT":
            return _error(error.category, 409, retryable=True)
        if error.category == "PERMISSION_PROFILE_BUSY":
            return _error(error.category, 503, retryable=True)
        if error.category == "SANDBOX_CLEANUP_REQUIRED":
            return _error(error.category, 503, retryable=True)
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)
    except Exception:
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)


async def reset_application_permission_profile(request: Request) -> JSONResponse:
    if (denied := _authorize(request)) is not None:
        return denied
    payload = await _body(request, {"expectedRevision"})
    revision = payload.get("expectedRevision") if payload is not None else None
    if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
        return JSONResponse({"error": "invalid_request"}, status_code=422)
    try:
        async with _service() as service:
            await service.reset(revision)
            return _response(await service.get_snapshot())
    except PermissionProfileError as error:
        if error.category == "PERMISSION_PROFILE_CONFLICT":
            return _error(error.category, 409, retryable=True)
        if error.category == "PERMISSION_PROFILE_BUSY":
            return _error(error.category, 503, retryable=True)
        if error.category == "SANDBOX_CLEANUP_REQUIRED":
            return _error(error.category, 503, retryable=True)
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)
    except Exception:
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)
