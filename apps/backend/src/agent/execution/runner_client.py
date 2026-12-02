from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TypeVar
from urllib.parse import urlsplit

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError
from pydantic import BaseModel, ValidationError

from src.agent.execution.contracts_generated import (
    Acknowledged,
    CancelExecution,
    CloseRun,
    ExecutionRequest,
    ExecutionUpdate,
    OpenSession,
    PreparedExecution,
    ReadExecution,
    ResolveNetwork,
    SessionHandle,
    StartExecution,
    WriteStdin,
)

_Result = TypeVar("_Result", bound=BaseModel)


class LocalExecutionError(RuntimeError):
    """Safe boundary error for the native execution service."""


class NativeRunnerClient:
    def __init__(self, session: ClientSession) -> None:
        self._session = session

    @classmethod
    @asynccontextmanager
    async def connect(cls, endpoint: str, token: str) -> AsyncIterator[NativeRunnerClient]:
        address = urlsplit(endpoint)
        if (
            address.scheme != "http"
            or address.hostname != "127.0.0.1"
            or address.port is None
            or address.path != "/mcp"
            or address.netloc != f"127.0.0.1:{address.port}"
            or address.query
            or address.fragment
            or not token
        ):
            raise LocalExecutionError("EXECUTION_SERVICE_UNAVAILABLE")
        try:
            async with (
                httpx2.AsyncClient(
                    trust_env=False,
                    headers={"authorization": f"Bearer {token}"},
                    timeout=10.0,
                    follow_redirects=False,
                ) as transport,
                streamable_http_client(endpoint, http_client=transport) as (incoming, outgoing),
                ClientSession(incoming, outgoing) as session,
            ):
                await session.initialize()
                yield cls(session)
        except (MCPError, httpx2.HTTPError, OSError) as error:
            raise LocalExecutionError("EXECUTION_SERVICE_UNAVAILABLE") from error
        except ExceptionGroup as error:
            rejected, remaining = error.split((LocalExecutionError, MCPError, httpx2.HTTPError, OSError))
            if remaining is not None or rejected is None:
                raise
            first = rejected.exceptions[0]
            while isinstance(first, BaseExceptionGroup):
                first = first.exceptions[0]
            category = str(first) if isinstance(first, LocalExecutionError) else "EXECUTION_SERVICE_UNAVAILABLE"
            raise LocalExecutionError(category) from error

    async def _call(self, name: str, request: BaseModel, response: type[_Result]) -> _Result:
        try:
            result = await self._session.call_tool(
                name, request.model_dump(mode="json", by_alias=True)
            )
        except MCPError as error:
            raise LocalExecutionError("EXECUTION_REQUEST_REJECTED") from error
        if result.is_error or result.structured_content is None:
            raise LocalExecutionError("EXECUTION_REQUEST_REJECTED")
        try:
            return response.model_validate(result.structured_content)
        except ValidationError as error:
            raise LocalExecutionError("INVALID_EXECUTION_RESPONSE") from error

    async def open_session(self, request: OpenSession) -> SessionHandle:
        return await self._call("open_session", request, SessionHandle)

    async def prepare(self, request: ExecutionRequest) -> PreparedExecution:
        return await self._call("prepare", request, PreparedExecution)

    async def execute(self, request: StartExecution) -> ExecutionUpdate:
        return await self._call("execute", request, ExecutionUpdate)

    async def get_execution(self, request: ReadExecution) -> ExecutionUpdate:
        return await self._call("get_execution", request, ExecutionUpdate)

    async def resolve_network(self, request: ResolveNetwork) -> ExecutionUpdate:
        return await self._call("resolve_network", request, ExecutionUpdate)

    async def write_stdin(self, request: WriteStdin) -> Acknowledged:
        return await self._call("write_stdin", request, Acknowledged)

    async def cancel(self, request: CancelExecution) -> ExecutionUpdate:
        return await self._call("cancel", request, ExecutionUpdate)

    async def close_session(self, request: SessionHandle) -> Acknowledged:
        return await self._call("close_session", request, Acknowledged)

    async def close_run(self, request: CloseRun) -> Acknowledged:
        return await self._call("close_run", request, Acknowledged)
