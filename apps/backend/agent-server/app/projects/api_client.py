from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import httpx


SAFE_PROJECT_ERROR_CATEGORIES = frozenset(
    {
        "PROJECT_NOT_FOUND",
        "PROJECT_UNAVAILABLE",
        "PROJECT_ARCHIVED",
        "WORKSPACE_BINDING_CHANGED",
    }
)


@dataclass(frozen=True, slots=True)
class RuntimeBinding:
    project_id: UUID
    workspace_binding_version: int
    project_status: str
    binding_availability: str
    sync_policy_version: int


@dataclass(frozen=True, slots=True)
class SystemProject:
    project_id: UUID
    binding_version: int


class ProjectRuntimeBindingError(RuntimeError):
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
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ProjectRuntimeBindingError("API_SERVER_UNAVAILABLE")
    return value.rstrip("/")


def _bearer_token(environment_name: str) -> str:
    token = os.environ.get(environment_name, "")
    if not token:
        raise ProjectRuntimeBindingError("API_SERVER_UNAVAILABLE")
    return token


def _json_payload(response: httpx.Response) -> object:
    try:
        return response.json()
    except ValueError:
        return None


def _project_error(response: httpx.Response) -> ProjectRuntimeBindingError:
    payload = _json_payload(response)
    category: str | None = None
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict) and isinstance(error.get("category"), str):
            category = error["category"]
    if category not in SAFE_PROJECT_ERROR_CATEGORIES:
        category = "API_SERVER_UNAVAILABLE"
    return ProjectRuntimeBindingError(category, status_code=response.status_code)


def _parse_runtime_binding(
    payload: object,
    *,
    project_id: UUID,
    expected_version: int,
) -> RuntimeBinding:
    if not isinstance(payload, dict):
        raise ProjectRuntimeBindingError("API_SERVER_UNAVAILABLE")
    expected_keys = {
        "projectId",
        "workspaceBindingVersion",
        "projectStatus",
        "bindingAvailability",
        "syncPolicyVersion",
    }
    if set(payload) != expected_keys:
        raise ProjectRuntimeBindingError("API_SERVER_UNAVAILABLE")
    try:
        response_project_id = UUID(str(payload["projectId"]))
    except (TypeError, ValueError) as error:
        raise ProjectRuntimeBindingError("API_SERVER_UNAVAILABLE") from error
    version = payload["workspaceBindingVersion"]
    sync_policy_version = payload["syncPolicyVersion"]
    if (
        response_project_id != project_id
        or isinstance(version, bool)
        or not isinstance(version, int)
        or version != expected_version
        or payload["projectStatus"] != "active"
        or payload["bindingAvailability"] != "available"
        or isinstance(sync_policy_version, bool)
        or not isinstance(sync_policy_version, int)
        or sync_policy_version <= 0
    ):
        raise ProjectRuntimeBindingError("PROJECT_UNAVAILABLE")
    return RuntimeBinding(
        project_id=response_project_id,
        workspace_binding_version=version,
        project_status="active",
        binding_availability="available",
        sync_policy_version=sync_policy_version,
    )


async def get_runtime_binding(
    project_id: UUID,
    expected_version: int,
) -> RuntimeBinding:
    """Revalidate a selected Project through the API Server internal contract."""

    try:
        base_url = _base_url("API_SERVER_URL")
        token = _bearer_token("API_SERVER_AGENT_TOKEN")
        async with httpx.AsyncClient(trust_env=False, timeout=5.0) as client:
            response = await client.get(
                f"{base_url}/api/internal/v1/projects/{project_id}/runtime-binding",
                params={"bindingVersion": expected_version},
                headers={"Authorization": f"Bearer {token}"},
            )
    except ProjectRuntimeBindingError:
        raise
    except (httpx.HTTPError, OSError) as error:
        raise ProjectRuntimeBindingError("API_SERVER_UNAVAILABLE") from error

    if response.status_code != 200:
        raise _project_error(response)
    return _parse_runtime_binding(
        _json_payload(response),
        project_id=project_id,
        expected_version=expected_version,
    )


def _parse_system_project(payload: object) -> SystemProject:
    if not isinstance(payload, dict):
        raise ProjectRuntimeBindingError("API_SERVER_UNAVAILABLE")
    if set(payload) != {
        "id",
        "systemKey",
        "name",
        "kind",
        "status",
        "sortOrder",
        "primaryWorkspace",
        "createdAt",
        "updatedAt",
    }:
        raise ProjectRuntimeBindingError("API_SERVER_UNAVAILABLE")
    workspace = payload["primaryWorkspace"]
    try:
        project_id = UUID(str(payload["id"]))
        binding_version = workspace["bindingVersion"]  # type: ignore[index]
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ProjectRuntimeBindingError("API_SERVER_UNAVAILABLE") from error
    if (
        payload["systemKey"] != "legacy-default"
        or payload["kind"] != "managed"
        or payload["status"] != "active"
        or not isinstance(binding_version, int)
        or isinstance(binding_version, bool)
        or binding_version <= 0
    ):
        raise ProjectRuntimeBindingError("PROJECT_UNAVAILABLE")
    return SystemProject(project_id=project_id, binding_version=binding_version)


async def ensure_legacy_default_project(
    *,
    display_name: str = "OpenDesign",
) -> SystemProject:
    """Ensure the Agent migration's one system Project through the API boundary."""

    try:
        base_url = _base_url("API_SERVER_URL")
        token = _bearer_token("API_SERVER_AGENT_TOKEN")
        async with httpx.AsyncClient(trust_env=False, timeout=5.0) as client:
            response = await client.put(
                f"{base_url}/api/internal/v1/projects/legacy-default",
                json={"displayName": display_name, "workspaceKind": "managed"},
                headers={"Authorization": f"Bearer {token}"},
            )
    except ProjectRuntimeBindingError:
        raise
    except (httpx.HTTPError, OSError) as error:
        raise ProjectRuntimeBindingError("API_SERVER_UNAVAILABLE") from error

    if response.status_code != 200:
        raise _project_error(response)
    return _parse_system_project(_json_payload(response))


def _agent_url() -> str:
    value = os.environ.get("AGENT_SERVER_URL", "").strip()
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise AgentThreadReadError("AGENT_SERVER_UNAVAILABLE")
    return value.rstrip("/")


async def get_thread_metadata(thread_id: UUID, *, role: str) -> dict[str, Any]:
    token_name = {
        "ui": "AGENT_SERVER_UI_TOKEN",
        "migration": "AGENT_SERVER_MIGRATION_TOKEN",
    }.get(role)
    if token_name is None:
        raise AgentThreadReadError("AGENT_SERVER_UNAVAILABLE")
    token = os.environ.get(token_name, "")
    if not token:
        raise AgentThreadReadError("AGENT_SERVER_UNAVAILABLE")
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=5.0) as client:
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
