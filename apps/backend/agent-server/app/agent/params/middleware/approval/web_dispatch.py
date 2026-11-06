"""Ephemeral, single-use handoff from the existing durable gate to web tools.

This is private execution evidence, never a permission source or run input. The
Gate is the sole owner of durable claims; only its admitted handler binds it.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForToolRun
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import StructuredTool
from pydantic import PrivateAttr

from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.params.middleware.approval.types import (
    ActionIdentity,
    ActionNormalizationError,
    NormalizedAction,
)


class WebDispatchError(RuntimeError):
    def __init__(self) -> None:
        self.category = "WEB_DISPATCH_PROOF_REQUIRED"
        super().__init__(self.category)


@dataclass(slots=True)
class _DispatchProof:
    identity: ActionIdentity
    action: NormalizedAction
    owner: asyncio.Task[Any]
    executor: asyncio.Task[Any] | None = None
    handoff_owner: asyncio.Task[Any] | None = None
    handoff_created: bool = False
    active: bool = True
    reserved: bool = False
    consumed: bool = False


_proof: ContextVar[_DispatchProof | None] = ContextVar("web_dispatch_proof", default=None)


def _matches(proof: _DispatchProof, tool_name: str, arguments: Mapping[str, object]) -> bool:
    try:
        action = ActionNormalizer().normalize({"name": tool_name, "args": dict(arguments)})
    except (ActionNormalizationError, ValueError, TypeError):
        return False
    return (
        action == proof.action
        and action.normalized_action_hash == proof.identity.normalized_action_hash
    )


@contextmanager
def bind_web_dispatch(
    action: NormalizedAction, identity: ActionIdentity, *, enabled: bool,
) -> Iterator[None]:
    task = asyncio.current_task()
    if enabled is not True or task is None or action.kind != "web_read":
        raise WebDispatchError()
    try:
        ActionIdentity.from_storage(identity.storage_value())
    except ValueError:
        raise WebDispatchError() from None
    proof = _DispatchProof(identity=identity, action=action.model_copy(deep=True), owner=task)
    parameters = {
        key: value for key, value in action.normalized_payload.items()
        if key not in {"provider", "operation"}
    }
    if not _matches(proof, action.tool_name, parameters):
        raise WebDispatchError()
    token = _proof.set(proof)
    try:
        yield
    finally:
        proof.active = False
        _proof.reset(token)


def consume_web_dispatch(tool_name: str, arguments: Mapping[str, object]) -> None:
    proof = _proof.get()
    task = asyncio.current_task()
    if (
        proof is None
        or not proof.active
        or proof.consumed
        or task is None
        or task is not (proof.executor if proof.reserved else proof.owner)
        or not _matches(proof, tool_name, arguments)
    ):
        raise WebDispatchError()
    proof.consumed = True


class _GuardedWebTool(StructuredTool):
    # Set only on a gate-created, per-request instance; never on catalog tools.
    _handoff_proof: _DispatchProof | None = PrivateAttr(default=None)

    async def ainvoke(
        self, input: Any, config: RunnableConfig | None = None, **kwargs: Any,
    ) -> Any:
        proof = _proof.get()
        if (
            proof is None
            or not proof.active
            or proof.reserved
            or proof.consumed
            or (self._handoff_proof is not proof and (proof.handoff_created or asyncio.current_task() is not proof.owner))
            or not isinstance(input, dict)
            or input.get("type") != "tool_call"
            or input.get("name") != proof.action.tool_name
            or input.get("id") != proof.identity.tool_call_id
        ):
            raise WebDispatchError()
        if self._handoff_proof is proof:
            # The explicit private capability is passed only through the trusted
            # per-call middleware chain. Ambient copied context is insufficient.
            if proof.handoff_owner is not None:
                raise WebDispatchError()
            proof.handoff_owner = asyncio.current_task()
        return await super().ainvoke(input, config=config, **kwargs)

    def _arun(
        self, *args: Any, config: RunnableConfig,
        run_manager: AsyncCallbackManagerForToolRun | None = None, **kwargs: Any,
    ) -> Awaitable[Any]:
        # Installed BaseTool.arun obtains this awaitable in the admitted owner
        # before coro_with_context schedules it. Reserve synchronously here;
        # an inherited context in any sibling task fails the owner check.
        proof = _proof.get()
        parameters = {
            key: value for key, value in kwargs.items() if key != "tool_call_id"
        }
        if (
            proof is None
            or not proof.active
            or proof.reserved
            or proof.consumed
            or asyncio.current_task() is not (proof.handoff_owner if self._handoff_proof is proof else proof.owner)
            or args
            or kwargs.get("tool_call_id") != proof.identity.tool_call_id
            or not _matches(proof, self.name, parameters)
        ):
            raise WebDispatchError()
        proof.reserved = True

        async def invoke() -> Any:
            task = asyncio.current_task()
            if not proof.active or proof.executor is not None or task is None:
                raise WebDispatchError()
            proof.executor = task
            try:
                return await super(_GuardedWebTool, self)._arun(
                    *args, config=config, run_manager=run_manager, **kwargs,
                )
            finally:
                proof.active = False

        return invoke()


def guard_web_dispatch_tool(tool: StructuredTool) -> StructuredTool:
    """Guard an official @tool result while retaining its schema and metadata.

    Its async callable must include the official InjectedToolCallId argument
    named tool_call_id and consume_web_dispatch immediately before HTTP. The
    model schema stays WebSearchInput/WebFetchInput; no authority is model input.
    """
    if (
        type(tool) is not StructuredTool
        or tool.coroutine is None
        or tool.func is not None
        or tool.name not in {"web_search", "web_fetch"}
    ):
        raise ValueError("invalid web tool")
    return _GuardedWebTool(**{
        name: getattr(tool, name) for name in StructuredTool.model_fields
    })


def handoff_web_dispatch_tool(tool: StructuredTool) -> StructuredTool:
    """Create a single-use tool capability for the admitted request chain.

    Only the claim-owning task can make it. It is not put in graph state,
    configuration, model input, or the global tool catalog.
    """
    proof = _proof.get()
    if (
        not isinstance(tool, _GuardedWebTool)
        or tool._handoff_proof is not None
        or proof is None
        or not proof.active
        or proof.reserved
        or proof.consumed
        or proof.handoff_created
        or asyncio.current_task() is not proof.owner
        or tool.name != proof.action.tool_name
    ):
        raise WebDispatchError()
    private = _GuardedWebTool(**{
        name: getattr(tool, name) for name in StructuredTool.model_fields
    })
    private._handoff_proof = proof
    proof.handoff_created = True
    return private
