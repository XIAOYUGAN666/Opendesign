from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Protocol, TypedDict

MiddlewareNames = set[str] | frozenset[str]
CallNext = Callable[[Any], Awaitable[Any]]


class MiddlewareSpec(TypedDict):
    name: str
    provides: MiddlewareNames
    requires: MiddlewareNames
    optional_requires: MiddlewareNames
    before: MiddlewareNames
    after: MiddlewareNames
    phases: MiddlewareNames


class AgentMiddleware(Protocol):
    name: str
    spec: MiddlewareSpec

    async def before_run(self, ctx: Any) -> None: ...

    async def after_run(self, ctx: Any, result: Any) -> None: ...

    async def before_model(self, ctx: Any, request: Any) -> None: ...

    async def wrap_model_call(self, ctx: Any, request: Any, call_next: CallNext) -> Any: ...

    async def after_model(self, ctx: Any, request: Any, response: Any) -> None: ...

    async def before_tool(self, ctx: Any, request: Any) -> None: ...

    async def wrap_tool_call(self, ctx: Any, request: Any, call_next: CallNext) -> Any: ...

    async def after_tool(self, ctx: Any, request: Any, result: Any) -> None: ...

    async def on_error(self, ctx: Any, error: BaseException) -> None: ...


class BaseAgentMiddleware:
    name = ""
    spec: MiddlewareSpec = {
        "name": "",
        "provides": frozenset(),
        "requires": frozenset(),
        "optional_requires": frozenset(),
        "before": frozenset(),
        "after": frozenset(),
        "phases": frozenset(),
    }

    async def before_run(self, ctx: Any) -> None:
        return None

    async def after_run(self, ctx: Any, result: Any) -> None:
        return None

    async def before_model(self, ctx: Any, request: Any) -> None:
        return None

    async def wrap_model_call(self, ctx: Any, request: Any, call_next: CallNext) -> Any:
        return await call_next(request)

    async def after_model(self, ctx: Any, request: Any, response: Any) -> None:
        return None

    async def before_tool(self, ctx: Any, request: Any) -> None:
        return None

    async def wrap_tool_call(self, ctx: Any, request: Any, call_next: CallNext) -> Any:
        return await call_next(request)

    async def after_tool(self, ctx: Any, request: Any, result: Any) -> None:
        return None

    async def on_error(self, ctx: Any, error: BaseException) -> None:
        return None
