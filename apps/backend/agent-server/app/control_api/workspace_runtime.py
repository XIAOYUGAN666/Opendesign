from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from secrets import compare_digest
from typing import AsyncIterator, Literal
from uuid import UUID

from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse

from app.workspace_runtime.api_server_client import (
    ApiServerWorkspaceClient,
    UnresolvedWorkspaceLease,
)
from app.workspace_runtime.environment import (
    WorkspaceRuntimeConfigurationError,
    load_api_server_environment,
    load_workspace_control_environment,
)
from app.workspace_runtime.recovery import (
    WorkspaceRuntimeRecoveryError,
    WorkspaceRuntimeRecoveryService,
)
from app.workspace_runtime.sandbox.lifecycle import WorkspaceSandboxLifecycle
from app.workspace_runtime.sandbox.repository import (
    PublicSandboxStoreAdapter,
    SandboxRepositoryError,
    SandboxStoreRepository,
)
from app.workspace_runtime.thread_client import AgentRuntimeThreadClient
from app.workspace_runtime.types import WorkspaceRuntimeClientError
from app.workspace_runtime.filesystem.sync import WorkspaceSynchronizer
from app.workspaces.api_client import WorkspaceRuntimeBindingError, get_runtime_binding
from app.workspaces.http_client import _read_timing, workspace_runtime_sdk_client

_SAFE_CONTROL_CATEGORIES = frozenset(
    {
        "WORKSPACE_UNAVAILABLE",
        "WORKSPACE_BINDING_CHANGED",
        "WORKSPACE_BUSY",
        "WORKSPACE_SYNC_CONFLICT",
        "WORKSPACE_APPLY_RECOVERY_REQUIRED",
        "WORKSPACE_CHANGESET_NOT_FOUND",
        "WORKSPACE_CHANGESET_INVALID",
        "API_SERVER_UNAVAILABLE",
        "WORKSPACE_RUNTIME_CONTRACT_VIOLATION",
        "E2B_CREDENTIAL_MISSING",
        "E2B_UNAVAILABLE",
        "SANDBOX_CLEANUP_REQUIRED",
        "SANDBOX_SESSION_LOST",
        "SANDBOX_RECOVERY_REQUIRED",
        "WORKSPACE_RUNTIME_RECOVERY_NOT_REQUIRED",
        "SANDBOX_MAPPING_INVALID",
        "SANDBOX_TEMPLATE_UNAVAILABLE",
    }
)
_MAX_RECONCILE_REQUEST_BYTES = 64
_logger = logging.getLogger(__name__)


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


def _api_client() -> ApiServerWorkspaceClient:
    return ApiServerWorkspaceClient(load_api_server_environment(os.environ))


@asynccontextmanager
async def _recovery_service() -> AsyncIterator[WorkspaceRuntimeRecoveryService]:
    environment = load_workspace_control_environment(os.environ)
    api = ApiServerWorkspaceClient(environment)
    async with workspace_runtime_sdk_client(environment) as client:
        repository = SandboxStoreRepository(PublicSandboxStoreAdapter(client.store))
        lifecycle = WorkspaceSandboxLifecycle(
            repository=repository,
            has_e2b_credential=bool(os.environ.get("E2B_API_KEY", "")),
        )
        yield WorkspaceRuntimeRecoveryService(
            api=api,
            repository=repository,
            lifecycle=lifecycle,
            synchronizer=WorkspaceSynchronizer(api),
            cleanup_available=bool(os.environ.get("E2B_API_KEY", "")),
        )


async def _unresolved_for_workspace(
    api: ApiServerWorkspaceClient, workspace_id: UUID
) -> tuple[UnresolvedWorkspaceLease, ...]:
    return await api.list_unresolved_workspace_run_leases(workspace_id=workspace_id)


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
    except WorkspaceRuntimeConfigurationError:
        _logger.warning("workspace runtime reconcile rejected: API_SERVER_UNAVAILABLE")
        return _control_error("API_SERVER_UNAVAILABLE")
    except (
        WorkspaceRuntimeClientError,
        WorkspaceRuntimeRecoveryError,
        SandboxRepositoryError,
    ) as error:
        safe_category = (
            error.category
            if error.category in _SAFE_CONTROL_CATEGORIES
            else "API_SERVER_UNAVAILABLE"
        )
        _logger.warning("workspace runtime reconcile rejected: %s", safe_category)
        return _control_error(error.category)
    except (ValueError, UnicodeDecodeError):
        return JSONResponse({"error": "invalid_request"}, status_code=422)
    return Response(status_code=204)


async def readiness(request: Request) -> JSONResponse:
    with _read_timing("readiness"):
        return await _readiness(request)


async def _readiness(request: Request) -> JSONResponse:
    if not _require_role(request, "ui"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        workspace_id = UUID(request.path_params["workspace_id"])
        binding_version = int(request.query_params["bindingVersion"])
        if binding_version <= 0:
            raise ValueError
        thread_value = request.query_params.get("threadId")
        thread_id = UUID(thread_value) if thread_value is not None else None
    except (KeyError, ValueError):
        return JSONResponse({"error": "invalid_request"}, status_code=422)
    response: dict[str, object] = {
        "schemaVersion": 1,
        "workspaceId": str(workspace_id),
        "workspaceBindingVersion": binding_version,
        "ready": True,
        "reason": None,
        "occupiedThreadId": None,
        "changeSetId": None,
        "expiresAt": None,
    }
    try:
        with _read_timing("binding"):
            binding = await get_runtime_binding(workspace_id, binding_version)
    except WorkspaceRuntimeBindingError as error:
        response["reason"] = (
            error.category
            if error.category in {"WORKSPACE_UNAVAILABLE", "WORKSPACE_BINDING_CHANGED"}
            else "WORKSPACE_UNAVAILABLE"
        )
        response["ready"] = False
        return JSONResponse(response)
    if (
        binding.workspace_id != workspace_id
        or binding.workspace_binding_version != binding_version
    ):
        response["reason"] = "WORKSPACE_BINDING_CHANGED"
        response["ready"] = False
        return JSONResponse(response)

    if thread_id is None:
        return JSONResponse(response)

    # Read only the selected LangGraph Thread. Workspace/thread metadata is
    # immutable, so a stale or cross-Workspace selection cannot expose another
    # Thread's conflict state.
    try:
        environment = load_workspace_control_environment(os.environ)
        with _read_timing("thread-metadata"):
            thread = await AgentRuntimeThreadClient(environment).get_workspace_thread(
                thread_id
            )
    except WorkspaceRuntimeConfigurationError:
        return _control_error("WORKSPACE_UNAVAILABLE")
    except WorkspaceRuntimeClientError as error:
        if error.category == "WORKSPACE_RUNTIME_THREAD_NOT_FOUND":
            response["ready"] = False
            response["reason"] = "WORKSPACE_BINDING_CHANGED"
            return JSONResponse(response)
        return _control_error("WORKSPACE_UNAVAILABLE")
    if (
        thread.metadata.workspace_id != workspace_id
        or thread.metadata.workspace_binding_version != binding_version
    ):
        response["ready"] = False
        response["reason"] = "WORKSPACE_BINDING_CHANGED"
        return JSONResponse(response)

    try:
        with _read_timing("recovery-lease-store"):
            async with _recovery_service() as recovery:
                inspection = await recovery.inspect(
                    workspace_id, binding_version, thread_id=thread_id
                )
    except WorkspaceRuntimeConfigurationError:
        return _control_error("WORKSPACE_UNAVAILABLE")
    except (
        WorkspaceRuntimeClientError,
        WorkspaceRuntimeRecoveryError,
        SandboxRepositoryError,
    ):
        return _control_error("WORKSPACE_UNAVAILABLE")
    relevant = inspection.lease
    if inspection.reason not in {
        "WORKSPACE_BUSY",
        "WORKSPACE_SYNC_CONFLICT",
        "WORKSPACE_APPLY_RECOVERY_REQUIRED",
    }:
        return JSONResponse(response)
    response["ready"] = False
    response["reason"] = inspection.reason
    if relevant is not None:
        response["occupiedThreadId"] = str(relevant.thread_id)
        response["changeSetId"] = (
            str(relevant.changeset_id) if relevant.changeset_id is not None else None
        )
        response["expiresAt"] = relevant.heartbeat_deadline
    return JSONResponse(response)


async def _associated_changeset(
    request: Request,
) -> tuple[ApiServerWorkspaceClient, UUID, UUID] | JSONResponse:
    if not _require_role(request, "ui"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        workspace_id = UUID(request.path_params["workspace_id"])
        changeset_id = UUID(request.path_params["changeset_id"])
        api = _api_client()
        leases = await _unresolved_for_workspace(api, workspace_id)
    except (KeyError, ValueError):
        return JSONResponse({"error": "invalid_request"}, status_code=422)
    except WorkspaceRuntimeConfigurationError:
        return _control_error("API_SERVER_UNAVAILABLE")
    except WorkspaceRuntimeClientError as error:
        return _control_error(error.category)
    if not any(lease.changeset_id == changeset_id for lease in leases):
        # Do not use a caller-provided opaque id to expose another Workspace.
        return _control_error("WORKSPACE_CHANGESET_NOT_FOUND", status_code=404)
    return api, workspace_id, changeset_id


async def export_changeset(request: Request) -> Response:
    associated = await _associated_changeset(request)
    if isinstance(associated, JSONResponse):
        return associated
    api, _, changeset_id = associated
    try:
        archive, filename = await api.export_workspace_changeset(changeset_id)
    except WorkspaceRuntimeClientError as error:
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
    except WorkspaceRuntimeClientError as error:
        return _control_error(error.category)
    return Response(status_code=204)


async def recover_changeset(request: Request) -> Response:
    associated = await _associated_changeset(request)
    if isinstance(associated, JSONResponse):
        return associated
    api, _, changeset_id = associated
    try:
        await api.recover_workspace_changeset(changeset_id)
    except WorkspaceRuntimeClientError as error:
        return _control_error(error.category)
    return Response(status_code=204)
