from __future__ import annotations

import os
from contextlib import asynccontextmanager
from secrets import compare_digest
from typing import AsyncIterator, Literal
from uuid import UUID

from langgraph_sdk import get_client
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse

from app.project_runtime.api_server_client import (
    ApiServerProjectClient,
    UnresolvedWorkspaceLease,
)
from app.project_runtime.environment import (
    ProjectRuntimeConfigurationError,
    load_api_server_environment,
    load_project_control_environment,
)
from app.project_runtime.recovery import (
    ProjectRuntimeRecoveryError,
    ProjectRuntimeRecoveryService,
)
from app.project_runtime.sandbox.lifecycle import ProjectSandboxLifecycle
from app.project_runtime.sandbox.repository import (
    PublicSandboxStoreAdapter,
    SandboxRepositoryError,
    SandboxStoreRepository,
)
from app.project_runtime.types import ProjectRuntimeClientError
from app.project_runtime.workspace.sync import WorkspaceSynchronizer
from app.projects.api_client import ProjectRuntimeBindingError, get_runtime_binding

_SAFE_CONTROL_CATEGORIES = frozenset(
    {
        "PROJECT_UNAVAILABLE",
        "WORKSPACE_BINDING_CHANGED",
        "PROJECT_WORKSPACE_BUSY",
        "WORKSPACE_SYNC_CONFLICT",
        "WORKSPACE_APPLY_RECOVERY_REQUIRED",
        "WORKSPACE_CHANGESET_NOT_FOUND",
        "WORKSPACE_CHANGESET_INVALID",
        "API_SERVER_UNAVAILABLE",
        "PROJECT_RUNTIME_CONTRACT_VIOLATION",
        "E2B_CREDENTIAL_MISSING",
        "E2B_UNAVAILABLE",
        "SANDBOX_CLEANUP_REQUIRED",
        "SANDBOX_SESSION_LOST",
        "SANDBOX_RECOVERY_REQUIRED",
        "PROJECT_RUNTIME_RECOVERY_NOT_REQUIRED",
        "SANDBOX_MAPPING_INVALID",
    }
)
_MAX_RECONCILE_REQUEST_BYTES = 64


def _bearer(request: Request) -> str:
    authorization = request.headers.get("authorization", "")
    scheme, separator, value = authorization.partition(" ")
    if (
        scheme.lower() != "bearer"
        or not separator
        or not value
        or value != value.strip()
        or " " in value
    ):
        return ""
    return value


def _require_role(request: Request, role: Literal["runtime", "ui"]) -> bool:
    token = _bearer(request)
    environment_name = (
        "AGENT_SERVER_RUNTIME_TOKEN" if role == "runtime" else "AGENT_SERVER_UI_TOKEN"
    )
    expected = os.environ.get(environment_name, "")
    return bool(expected) and compare_digest(token, expected)


def _control_error(category: str, *, status_code: int = 503) -> JSONResponse:
    safe_category = (
        category if category in _SAFE_CONTROL_CATEGORIES else "API_SERVER_UNAVAILABLE"
    )
    return JSONResponse({"error": {"category": safe_category}}, status_code=status_code)


def _api_client() -> ApiServerProjectClient:
    return ApiServerProjectClient(load_api_server_environment(os.environ))


@asynccontextmanager
async def _recovery_service() -> AsyncIterator[ProjectRuntimeRecoveryService]:
    environment = load_project_control_environment(os.environ)
    api = ApiServerProjectClient(environment)
    headers = {
        "authorization": "Bearer "
        + environment.agent_server_runtime_token.get_secret_value()
    }
    async with get_client(url=environment.agent_server_url, headers=headers) as client:
        repository = SandboxStoreRepository(PublicSandboxStoreAdapter(client.store))
        lifecycle = ProjectSandboxLifecycle(
            repository=repository,
            has_e2b_credential=bool(os.environ.get("E2B_API_KEY", "")),
        )
        yield ProjectRuntimeRecoveryService(
            api=api,
            repository=repository,
            lifecycle=lifecycle,
            synchronizer=WorkspaceSynchronizer(api),
            cleanup_available=bool(os.environ.get("E2B_API_KEY", "")),
        )


async def _unresolved_for_project(
    api: ApiServerProjectClient, project_id: UUID
) -> tuple[UnresolvedWorkspaceLease, ...]:
    return await api.list_unresolved_workspace_run_leases(project_id=project_id)


async def reconcile(request: Request) -> Response:
    """Classify durable API/Store state without executing or applying work."""

    if not _require_role(request, "runtime"):
        return Response(status_code=403)
    try:
        length = request.headers.get("content-length")
        if length is not None and (
            not length.isdecimal() or int(length) > _MAX_RECONCILE_REQUEST_BYTES
        ):
            return JSONResponse({"error": "invalid_request"}, status_code=422)
        payload = await request.json()
        if payload != {"schemaVersion": 1}:
            return JSONResponse({"error": "invalid_request"}, status_code=422)
        async with _recovery_service() as recovery:
            await recovery.reconcile()
    except ProjectRuntimeConfigurationError:
        return _control_error("API_SERVER_UNAVAILABLE")
    except (
        ProjectRuntimeClientError,
        ProjectRuntimeRecoveryError,
        SandboxRepositoryError,
    ) as error:
        return _control_error(error.category)
    except (ValueError, UnicodeDecodeError):
        return JSONResponse({"error": "invalid_request"}, status_code=422)
    return Response(status_code=204)


async def readiness(request: Request) -> JSONResponse:
    if not _require_role(request, "ui"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        project_id = UUID(request.path_params["project_id"])
        binding_version = int(request.query_params["bindingVersion"])
        if binding_version <= 0:
            raise ValueError
    except (KeyError, ValueError):
        return JSONResponse({"error": "invalid_request"}, status_code=422)
    response: dict[str, object] = {
        "schemaVersion": 1,
        "projectId": str(project_id),
        "workspaceBindingVersion": binding_version,
        "ready": False,
        "reason": "E2B_CREDENTIAL_MISSING",
        "occupiedThreadId": None,
        "changeSetId": None,
        "expiresAt": None,
    }
    # Credential absence must not create an API lease or a provider resource.
    if not os.environ.get("E2B_API_KEY", ""):
        return JSONResponse(response)
    try:
        binding = await get_runtime_binding(project_id, binding_version)
    except ProjectRuntimeBindingError as error:
        response["reason"] = (
            error.category
            if error.category in {"PROJECT_UNAVAILABLE", "WORKSPACE_BINDING_CHANGED"}
            else "E2B_UNAVAILABLE"
        )
        return JSONResponse(response)
    if (
        binding.project_id != project_id
        or binding.workspace_binding_version != binding_version
    ):
        response["reason"] = "WORKSPACE_BINDING_CHANGED"
        return JSONResponse(response)
    try:
        async with _recovery_service() as recovery:
            inspection = await recovery.inspect(project_id, binding_version)
    except ProjectRuntimeConfigurationError:
        response["reason"] = "E2B_UNAVAILABLE"
        return JSONResponse(response)
    except (
        ProjectRuntimeClientError,
        ProjectRuntimeRecoveryError,
        SandboxRepositoryError,
    ):
        response["reason"] = "E2B_UNAVAILABLE"
        return JSONResponse(response)
    relevant = inspection.lease
    if inspection.reason is None:
        response["ready"] = True
        response["reason"] = None
        return JSONResponse(response)
    response["reason"] = inspection.reason
    if relevant is not None:
        response["occupiedThreadId"] = str(relevant.thread_id)
        response["changeSetId"] = (
            str(relevant.changeset_id) if relevant.changeset_id is not None else None
        )
        response["expiresAt"] = relevant.heartbeat_deadline
    return JSONResponse(response)


def _session_request(
    request: Request, *, binding_required: bool
) -> tuple[UUID, int | None] | JSONResponse:
    if not _require_role(request, "ui"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        project_id = UUID(request.path_params["project_id"])
        binding_version = (
            int(request.query_params["bindingVersion"]) if binding_required else None
        )
        if binding_version is not None and binding_version <= 0:
            raise ValueError
    except (KeyError, ValueError):
        return JSONResponse({"error": "invalid_request"}, status_code=422)
    return project_id, binding_version


async def _run_session_action(
    request: Request, *, action: Literal["recover", "cleanup", "abandon"]
) -> Response:
    parsed = _session_request(request, binding_required=action != "cleanup")
    if isinstance(parsed, JSONResponse):
        return parsed
    project_id, binding_version = parsed
    try:
        async with _recovery_service() as recovery:
            if action == "recover":
                assert binding_version is not None
                await recovery.recover(project_id, binding_version)
            elif action == "cleanup":
                await recovery.cleanup(project_id)
            else:
                assert binding_version is not None
                await recovery.abandon(project_id, binding_version)
    except ProjectRuntimeConfigurationError:
        return _control_error("API_SERVER_UNAVAILABLE")
    except (
        ProjectRuntimeClientError,
        ProjectRuntimeRecoveryError,
        SandboxRepositoryError,
    ) as error:
        return _control_error(error.category, status_code=409)
    except Exception as error:
        category = getattr(error, "category", "E2B_UNAVAILABLE")
        return _control_error(category, status_code=409)
    return Response(status_code=204)


async def recover_session(request: Request) -> Response:
    return await _run_session_action(request, action="recover")


async def cleanup_session(request: Request) -> Response:
    return await _run_session_action(request, action="cleanup")


async def abandon_session(request: Request) -> Response:
    return await _run_session_action(request, action="abandon")


async def _associated_changeset(
    request: Request,
) -> tuple[ApiServerProjectClient, UUID, UUID] | JSONResponse:
    if not _require_role(request, "ui"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        project_id = UUID(request.path_params["project_id"])
        changeset_id = UUID(request.path_params["changeset_id"])
        api = _api_client()
        leases = await _unresolved_for_project(api, project_id)
    except (KeyError, ValueError):
        return JSONResponse({"error": "invalid_request"}, status_code=422)
    except ProjectRuntimeConfigurationError:
        return _control_error("API_SERVER_UNAVAILABLE")
    except ProjectRuntimeClientError as error:
        return _control_error(error.category)
    if not any(lease.changeset_id == changeset_id for lease in leases):
        # Do not use a caller-provided opaque id to expose another Project.
        return _control_error("WORKSPACE_CHANGESET_NOT_FOUND", status_code=404)
    return api, project_id, changeset_id


async def export_changeset(request: Request) -> Response:
    associated = await _associated_changeset(request)
    if isinstance(associated, JSONResponse):
        return associated
    api, _, changeset_id = associated
    try:
        archive, filename = await api.export_workspace_changeset(changeset_id)
    except ProjectRuntimeClientError as error:
        return _control_error(error.category)
    return StreamingResponse(
        iter((archive,)),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(archive)),
            "X-Content-Type-Options": "nosniff",
        },
    )


async def abandon_changeset(request: Request) -> Response:
    associated = await _associated_changeset(request)
    if isinstance(associated, JSONResponse):
        return associated
    api, _, changeset_id = associated
    try:
        await api.abandon_workspace_changeset(changeset_id)
    except ProjectRuntimeClientError as error:
        return _control_error(error.category)
    return Response(status_code=204)


async def recover_changeset(request: Request) -> Response:
    associated = await _associated_changeset(request)
    if isinstance(associated, JSONResponse):
        return associated
    api, _, changeset_id = associated
    try:
        await api.recover_workspace_changeset(changeset_id)
    except ProjectRuntimeClientError as error:
        return _control_error(error.category)
    return Response(status_code=204)
