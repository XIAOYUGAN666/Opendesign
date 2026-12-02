from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass

from src.agent.execution.contracts_generated import (
    Action1,
    Action2,
    Action3,
    Action4,
    Action5,
    Action6,
    Action7,
    CancelExecution,
    CloseRun,
    ExecutionEvent1,
    ExecutionEvent2,
    ExecutionRequest,
    OpenSession,
    PreparedExecution,
    ReadExecution,
    RequestedScope1,
    RequestedScope2,
    RequestedScope3,
    RequestedScope4,
    ResolveNetwork,
    SessionHandle,
    StartExecution,
)
from src.agent.execution.runner_client import LocalExecutionError, NativeRunnerClient
from src.agent.runtime.run_context import EffectiveRunContext

NetworkReview = Callable[[ExecutionEvent1], Awaitable[bool]]
NativeAction = Action1 | Action2 | Action3 | Action4 | Action5 | Action6 | Action7
NativeScope = RequestedScope1 | RequestedScope2 | RequestedScope3 | RequestedScope4


@dataclass(frozen=True, slots=True)
class NativeResult:
    state: str
    output: str
    exit_code: int | None


async def close_native_run(effective: EffectiveRunContext) -> None:
    endpoint = os.environ.get("EXECUTION_RUNNER_URL")
    token = os.environ.get("EXECUTION_RUNNER_TOKEN")
    if endpoint and token:
        async with NativeRunnerClient.connect(endpoint, token) as client:
            await client.close_run(CloseRun(
                threadId=effective.thread_id,
                logicalRunId=effective.logical_run_id,
                workspaceId=effective.workspace_id,
                bindingVersion=effective.workspace_binding_version,
            ))


class NativeRunSession:
    """A logical run's handle can survive separate MCP transport connections."""

    def __init__(self, authority: OpenSession) -> None:
        self._authority = authority
        self._handle: SessionHandle | None = None
        self._open_lock = asyncio.Lock()

    @asynccontextmanager
    async def _connect(self) -> AsyncIterator[NativeRunnerClient]:
        endpoint = os.environ.get("EXECUTION_RUNNER_URL", "")
        token = os.environ.get("EXECUTION_RUNNER_TOKEN", "")
        async with NativeRunnerClient.connect(endpoint, token) as client:
            yield client

    async def prepare(
        self,
        execution_id: str,
        action: NativeAction,
        *,
        cwd: str | None = None,
        requested: Sequence[NativeScope] = (),
        authorized: Sequence[NativeScope] = (),
        input_directory: str | None = None,
        timeout_seconds: int | None = None,
    ) -> PreparedExecution:
        async with self._connect() as client:
            async with self._open_lock:
                if self._handle is None:
                    self._handle = await client.open_session(self._authority)
            return await client.prepare(
                ExecutionRequest(
                    executionId=execution_id,
                    session=self._handle.handle,
                    cwd=cwd,
                    action=action,
                    requested=list(requested),
                    authorized=list(authorized),
                    inputDirectory=input_directory,
                    timeoutSeconds=timeout_seconds,
                )
            )

    async def dispatch(
        self, prepared: PreparedExecution, *, approved: bool, review: NetworkReview
    ) -> NativeResult:
        try:
            async with self._connect() as client:
                update = await client.execute(
                    StartExecution(
                        executionId=prepared.execution_id,
                        approvalId=prepared.approval_id,
                        approved=approved,
                        granted=prepared.scopes if approved else [],
                    )
                )
                if update.execution_id != prepared.execution_id:
                    raise LocalExecutionError("INVALID_EXECUTION_RESPONSE")
            return await self.collect(prepared.execution_id, review=review)
        except asyncio.CancelledError:
            with suppress(LocalExecutionError):
                await asyncio.shield(self.cancel(prepared.execution_id))
            raise

    async def collect(self, execution_id: str, *, review: NetworkReview) -> NativeResult:
        cursor = 0
        output: list[str] = []
        while True:
            prompt = None
            async with self._connect() as client:
                while prompt is None:
                    update = await client.get_execution(ReadExecution(executionId=execution_id, after=cursor))
                    if update.execution_id != execution_id or update.cursor < cursor:
                        raise LocalExecutionError("INVALID_EXECUTION_RESPONSE")
                    cursor = update.cursor
                    if isinstance(update.event, ExecutionEvent2):
                        output.append(update.event.text)
                    elif isinstance(update.event, ExecutionEvent1):
                        if update.state in {"running", "waiting"}:
                            prompt = update.event
                    elif update.state in {"succeeded", "failed", "rejected", "cancelled", "unknown"}:
                        return NativeResult(update.state, "".join(output), update.exit_code)
                    else:
                        await asyncio.sleep(0.04)
            allowed = await review(prompt)
            async with self._connect() as client:
                await client.resolve_network(ResolveNetwork(
                    executionId=execution_id, requestId=prompt.request_id, allowed=allowed,
                ))

    async def cancel(self, execution_id: str) -> None:
        async with self._connect() as client:
            await client.cancel(CancelExecution(executionId=execution_id))

    async def close(self) -> None:
        if self._handle is not None:
            async with self._connect() as client:
                await client.close_session(self._handle)
            self._handle = None
