from __future__ import annotations

from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from src.agent.permission_profile.repository import PermissionProfileError
from src.agent.permission_profile.rules import RuleDefinition
from src.agent.workspace.api_client import WorkspaceRuntimeBindingError, get_runtime_binding
from src.agent.workspace.environment import WorkspaceRuntimeConfigurationError
from src.agent.workspace.thread_binding import ThreadBinding
from src.interfaces.langgraph.routes.permission_profile import (
    _authorize,
    _error,
    application_permission_profile_service,
)

Revision = Annotated[int, Field(ge=0, strict=True)]


class _SaveRule(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    expected_revision: Revision = Field(alias="expectedRevision")
    rule: RuleDefinition


async def workspace_permission_rules(request: Request) -> JSONResponse:
    if (denied := _authorize(request)) is not None:
        return denied
    workspace_id: UUID = request.path_params["workspace_id"]
    rule_id: UUID | None = request.path_params.get("rule_id")
    try:
        binding_version = int(request.query_params["bindingVersion"])
        if not 0 < binding_version <= 2**32 - 1:
            raise ValueError("invalid binding version")
        expected_revision = 0
        rule: RuleDefinition | None = None
        if request.method == "POST":
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 48 * 1024:
                    return JSONResponse({"error": "invalid_request"}, status_code=422)
            data = _SaveRule.model_validate_json(body)
            rule = data.rule
            expected_revision = data.expected_revision
        elif request.method == "DELETE":
            expected_revision = int(request.query_params["expectedRevision"])
            if expected_revision < 0:
                raise ValueError("invalid rule revision")
    except (KeyError, ValueError, ValidationError):
        return JSONResponse({"error": "invalid_request"}, status_code=422)

    try:
        await get_runtime_binding(workspace_id, binding_version)
        binding = ThreadBinding(workspace_id, binding_version)
        async with application_permission_profile_service() as service:
            if request.method in {"GET", "HEAD"}:
                result = await service.get_rules(binding)
            else:
                result = await service.update_rules(
                    binding, expected_revision, add=rule, remove=rule_id,
                )
            return JSONResponse(result.model_dump(mode="json", by_alias=True))
    except WorkspaceRuntimeBindingError as error:
        if error.category == "WORKSPACE_BINDING_CHANGED":
            return _error("PERMISSION_PROFILE_CONFLICT", 409, retryable=True)
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)
    except PermissionProfileError as error:
        if error.category == "PERMISSION_PROFILE_CONFLICT":
            return _error(error.category, 409, retryable=True)
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)
    except WorkspaceRuntimeConfigurationError:
        return _error("PERMISSION_PROFILE_UNAVAILABLE", 503, retryable=True)


_BASE = "/application/permission-rules/workspaces/{workspace_id:uuid}"
routes = [
    Route(_BASE, workspace_permission_rules, methods=["GET", "POST"]),
    Route(_BASE + "/{rule_id:uuid}", workspace_permission_rules, methods=["DELETE"]),
]
