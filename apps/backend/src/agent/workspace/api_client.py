from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import httpx

from src.agent.workspace.environment import canonical_loopback_url
from src.agent.workspace.http_client import workspace_http_client


SAFE_WORKSPACE_ERROR_CATEGORIES = frozenset(
    {
        "WORKSPACE_NOT_FOUND",
        "WORKSPACE_UNAVAILABLE",
        "WORKSPACE_ARCHIVED",
        "WORKSPACE_BINDING_CHANGED",
    }
)


@dataclass(frozen=True, slots=True)
class RuntimeBinding:
    workspace_id: UUID
    workspace_binding_version: int
    workspace_status: str
    binding_availability: str
    sync_policy_version: int


class WorkspaceRuntimeBindingError(RuntimeError):
    def __init__(self, category: str, *, status_code: int = 503) -> None:
        super().__init__(category)
        self.category = category
        self.status_code = status_code


class AgentThreadReadError(RuntimeError):
    def __init__(self, category: str, *, status_code: int = 503) -> None:
        super().__init__(category)
        self.category = category
        self.status_code = status_code


def _base_url(environment_name: str) -> str:
    value = os.environ.get(environment_name, "").strip()
    canonical = canonical_loopback_url(value)
    if canonical is None:
        raise WorkspaceRuntimeBindingError("API_SERVER_UNAVAILABLE")
    return canonical


def _bearer_token(environment_name: str) -> str:
    token = os.environ.get(environment_name, "")
    if not token:
        raise WorkspaceRuntimeBindingError("API_SERVER_UNAVAILABLE")
    return token


def _json_payload(response: httpx.Response) -> object:
    try:
        return response.json()
    except ValueError:
        return None


def _workspace_error(response: httpx.Response) -> WorkspaceRuntimeBindingError:
    payload = _json_payload(response)
    category: str | None = None
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict) and isinstance(error.get("category"), str):
            category = error["category"]
    if category not in SAFE_WORKSPACE_ERROR_CATEGORIES:
        category = "API_SERVER_UNAVAILABLE"
    return WorkspaceRuntimeBindingError(category, status_code=response.status_code)


def _parse_runtime_binding(
    payload: object,
    *,
    workspace_id: UUID,
    expected_version: int,
) -> RuntimeBinding:
    if not isinstance(payload, dict):
        raise WorkspaceRuntimeBindingError("API_SERVER_UNAVAILABLE")
    expected_keys = {
        "workspaceId",
        "workspaceBindingVersion",
        "workspaceStatus",
        "bindingAvailability",
        "syncPolicyVersion",
    }
    if set(payload) != expected_keys:
        raise WorkspaceRuntimeBindingError("API_SERVER_UNAVAILABLE")
    try:
        response_workspace_id = UUID(str(payload["workspaceId"]))
    except (TypeError, ValueError) as error:
        raise WorkspaceRuntimeBindingError("API_SERVER_UNAVAILABLE") from error
    version = payload["workspaceBindingVersion"]
    sync_policy_version = payload["syncPolicyVersion"]
    if (
        response_workspace_id != workspace_id
        or isinstance(version, bool)
        or not isinstance(version, int)
        or version != expected_version
        or payload["workspaceStatus"] != "active"
        or payload["bindingAvailability"] != "available"
        or isinstance(sync_policy_version, bool)
        or not isinstance(sync_policy_version, int)
        or sync_policy_version <= 0
    ):
        raise WorkspaceRuntimeBindingError("WORKSPACE_UNAVAILABLE")
    return RuntimeBinding(
        workspace_id=response_workspace_id,
        workspace_binding_version=version,
        workspace_status="active",
        binding_availability="available",
        sync_policy_version=sync_policy_version,
    )


async def get_runtime_binding(
    workspace_id: UUID,
    expected_version: int,
) -> RuntimeBinding:
    """Revalidate a selected Workspace through the API Server internal contract."""

    try:
        base_url = _base_url("API_SERVER_URL")
        token = _bearer_token("API_SERVER_AGENT_TOKEN")
        async with workspace_http_client() as client:
            response = await client.get(
                f"{base_url}/api/internal/v1/workspaces/{workspace_id}/runtime-binding",
                params={"bindingVersion": expected_version},
                headers={"Authorization": f"Bearer {token}"},
            )
    except WorkspaceRuntimeBindingError:
        raise
    except (httpx.HTTPError, OSError) as error:
        raise WorkspaceRuntimeBindingError("API_SERVER_UNAVAILABLE") from error

    if response.status_code != 200:
        raise _workspace_error(response)
    return _parse_runtime_binding(
        _json_payload(response),
        workspace_id=workspace_id,
        expected_version=expected_version,
    )


def _agent_url() -> str:
    value = os.environ.get("AGENT_SERVER_URL", "").strip()
    canonical = canonical_loopback_url(value)
    if canonical is None:
        raise AgentThreadReadError("AGENT_SERVER_UNAVAILABLE")
    return canonical


async def get_thread_metadata(thread_id: UUID) -> dict[str, Any]:
    token = os.environ.get("AGENT_SERVER_UI_TOKEN", "")
    if not token:
        raise AgentThreadReadError("AGENT_SERVER_UNAVAILABLE")
    try:
        async with workspace_http_client() as client:
            response = await client.get(
                f"{_agent_url()}/threads/{thread_id}",
                headers={"Authorization": f"Bearer {token}"},
            )
    except (AgentThreadReadError, httpx.HTTPError, OSError) as error:
        if isinstance(error, AgentThreadReadError):
            raise
        raise AgentThreadReadError("AGENT_SERVER_UNAVAILABLE") from error

    if response.status_code == 404:
        raise AgentThreadReadError("THREAD_NOT_FOUND", status_code=404)
    if response.status_code != 200:
        raise AgentThreadReadError("AGENT_SERVER_UNAVAILABLE", status_code=response.status_code)
    payload = _json_payload(response)
    if not isinstance(payload, dict) or not isinstance(payload.get("metadata"), dict):
        raise AgentThreadReadError("AGENT_SERVER_UNAVAILABLE")
    return dict(payload["metadata"])
