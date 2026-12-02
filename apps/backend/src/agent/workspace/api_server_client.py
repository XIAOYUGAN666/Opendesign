from __future__ import annotations

import json
from collections.abc import Mapping
from uuid import UUID

import httpx
from pydantic import ValidationError

from src.agent.workspace.api_client import SAFE_WORKSPACE_ERROR_CATEGORIES
from src.agent.workspace.environment import ApiServerEnvironment
from src.agent.workspace.http_client import _read_timing, workspace_runtime_http_client
from src.agent.workspace.types import WorkspaceRuntimeBinding, WorkspaceRuntimeClientError

_CONNECT_TIMEOUT_SECONDS = 2.0
_READ_TIMEOUT_SECONDS = 3.0
_TOTAL_TIMEOUT_SECONDS = 5.0
_MAX_RESPONSE_BYTES = 64 * 1024


class ApiServerWorkspaceClient:
    def __init__(
        self,
        environment: ApiServerEnvironment,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._environment = environment
        self._transport = transport

    async def get_runtime_binding(
        self,
        workspace_id: UUID,
        workspace_binding_version: int,
    ) -> WorkspaceRuntimeBinding:
        response = await self._request(
            "GET",
            f"/api/internal/v1/workspaces/{workspace_id}/runtime-binding",
            params={"bindingVersion": workspace_binding_version},
        )
        if response.status_code != httpx.codes.OK:
            raise _api_error(response)
        payload = await _read_json(response)
        try:
            binding = WorkspaceRuntimeBinding.model_validate(payload)
        except ValidationError as error:
            raise WorkspaceRuntimeClientError(
                "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
            ) from error
        if (
            binding.workspace_id != workspace_id
            or binding.workspace_binding_version != workspace_binding_version
        ):
            raise WorkspaceRuntimeClientError("WORKSPACE_BINDING_CHANGED")
        return binding

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, object] | None = None,
        json: Mapping[str, object] | None = None,
        content: bytes | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        timeout = httpx.Timeout(
            timeout=_TOTAL_TIMEOUT_SECONDS,
            connect=_CONNECT_TIMEOUT_SECONDS,
            read=_READ_TIMEOUT_SECONDS,
            write=_READ_TIMEOUT_SECONDS,
        )
        try:
            with _read_timing("api-request"):
                async with workspace_runtime_http_client(transport=self._transport) as client:
                    request_headers = {
                        "Authorization": "Bearer "
                        + self._environment.api_server_agent_token.get_secret_value()
                    }
                    if headers is not None:
                        request_headers.update(headers)
                    response = await client.request(
                        method,
                        f"{self._environment.api_server_url}{path}",
                        params=params,
                        json=json,
                        content=content,
                        headers=request_headers,
                        timeout=timeout,
                        follow_redirects=False,
                    )
                    if response.status_code not in {httpx.codes.OK, httpx.codes.CREATED}:
                        raise _api_error(response)
                    return response
        except httpx.TimeoutException as error:
            raise WorkspaceRuntimeClientError("API_SERVER_UNAVAILABLE") from error
        except httpx.HTTPError as error:
            raise WorkspaceRuntimeClientError("API_SERVER_UNAVAILABLE") from error


def _api_error(response: httpx.Response) -> WorkspaceRuntimeClientError:
    category = "API_SERVER_UNAVAILABLE"
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if isinstance(payload, Mapping):
        error = payload.get("error")
        if isinstance(error, Mapping) and isinstance(error.get("category"), str):
            category = error["category"]
    if category not in SAFE_WORKSPACE_ERROR_CATEGORIES:
        category = "API_SERVER_UNAVAILABLE"
    return WorkspaceRuntimeClientError(category)


async def _read_json(response: httpx.Response) -> object:
    declared_length = response.headers.get("content-length")
    try:
        declared_size = int(declared_length) if declared_length is not None else None
    except ValueError as error:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION") from error
    if declared_size is not None and (
        declared_size < 0 or declared_size > _MAX_RESPONSE_BYTES
    ):
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
    content = bytearray()
    async for chunk in response.aiter_bytes():
        content.extend(chunk)
        if len(content) > _MAX_RESPONSE_BYTES:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
    try:
        return json.loads(content)
    except ValueError as error:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION") from error
