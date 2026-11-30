from __future__ import annotations

import json
from collections.abc import Mapping
from uuid import UUID

import httpx
from pydantic import ValidationError
from src.agent.workspace.http_client import _read_timing, workspace_runtime_http_client

from src.agent.workspace.environment import WorkspaceControlEnvironment
from src.agent.workspace.types import (
    WorkspaceRuntimeClientError,
    WorkspaceRuntimeThread,
    WorkspaceRuntimeThreadMetadata,
)

_CONNECT_TIMEOUT_SECONDS = 2.0
_READ_TIMEOUT_SECONDS = 3.0
_TOTAL_TIMEOUT_SECONDS = 5.0
# Official Threads.get includes graph values; keep the existing checkpoint wire
# budget separate from the strict, narrow metadata budget.
_MAX_RESPONSE_BYTES = 8 * 1024 * 1024
_MAX_METADATA_BYTES = 64 * 1024


class AgentRuntimeThreadClient:
    def __init__(
        self,
        environment: WorkspaceControlEnvironment,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._environment = environment
        self._transport = transport

    async def get_workspace_thread(self, thread_id: UUID) -> WorkspaceRuntimeThread:
        response = await self._request(thread_id)
        if response.status_code == httpx.codes.NOT_FOUND:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_THREAD_NOT_FOUND")
        if response.status_code != httpx.codes.OK:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_THREAD_UNAVAILABLE")
        payload = await _read_json(response)
        # The public LangGraph Thread resource carries server-managed fields
        # (for example timestamps) alongside the two values this narrow
        # internal client owns.  Validate and consume only those two values;
        # thread metadata itself remains strict below.
        if not isinstance(payload, Mapping):
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        try:
            raw_metadata = payload.get("metadata")
            metadata_bytes = json.dumps(raw_metadata, ensure_ascii=False, allow_nan=False).encode("utf-8")
            if len(metadata_bytes) > _MAX_METADATA_BYTES:
                raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
            returned_id = UUID(str(payload.get("thread_id")))
            metadata = WorkspaceRuntimeThreadMetadata.model_validate(raw_metadata)
        except (TypeError, ValueError, ValidationError) as error:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION") from error
        if returned_id != thread_id:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
        return WorkspaceRuntimeThread(thread_id=returned_id, metadata=metadata)

    async def _request(self, thread_id: UUID) -> httpx.Response:
        timeout = httpx.Timeout(
            timeout=_TOTAL_TIMEOUT_SECONDS,
            connect=_CONNECT_TIMEOUT_SECONDS,
            read=_READ_TIMEOUT_SECONDS,
            write=_READ_TIMEOUT_SECONDS,
        )
        try:
            with _read_timing("thread-request"):
                async with workspace_runtime_http_client(transport=self._transport) as client:
                    return await client.get(
                        f"{self._environment.agent_server_url}/threads/{thread_id}",
                        headers={
                            "Authorization": "Bearer "
                            + self._environment.agent_server_runtime_token.get_secret_value()
                        },
                        timeout=timeout,
                        follow_redirects=False,
                    )
        except httpx.TimeoutException as error:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_THREAD_TIMEOUT") from error
        except httpx.HTTPError as error:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_THREAD_UNAVAILABLE") from error


async def _read_json(response: httpx.Response) -> object:
    declared_length = response.headers.get("content-length")
    try:
        declared_size = int(declared_length) if declared_length is not None else None
    except ValueError as error:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION") from error
    if declared_size is not None and (declared_size < 0 or declared_size > _MAX_RESPONSE_BYTES):
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
    content = bytearray()
    async for chunk in response.aiter_bytes():
        content.extend(chunk)
        if len(content) > _MAX_RESPONSE_BYTES:
            raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION")
    try:
        return response.json() if not content else json.loads(content)
    except ValueError as error:
        raise WorkspaceRuntimeClientError("WORKSPACE_RUNTIME_CONTRACT_VIOLATION") from error
