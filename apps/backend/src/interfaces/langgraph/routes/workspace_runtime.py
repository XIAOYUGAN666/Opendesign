from __future__ import annotations

import os
from secrets import compare_digest
from typing import Literal
from uuid import UUID

from starlette.requests import Request
from starlette.responses import JSONResponse

from src.agent.workspace.api_client import WorkspaceRuntimeBindingError, get_runtime_binding
from src.agent.workspace.environment import WorkspaceRuntimeConfigurationError, load_workspace_control_environment
from src.agent.workspace.http_client import _read_timing
from src.agent.workspace.thread_client import AgentRuntimeThreadClient
from src.agent.workspace.types import WorkspaceRuntimeClientError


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


def _control_error(category: str) -> JSONResponse:
    return JSONResponse({"error": {"category": category}}, status_code=503)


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
        with _read_timing("thread-metadata"):
            environment = load_workspace_control_environment(os.environ)
            thread = await AgentRuntimeThreadClient(environment).get_workspace_thread(thread_id)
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

    return JSONResponse(response)
