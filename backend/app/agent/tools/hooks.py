from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any

from langchain_core.messages import ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest


@dataclass(slots=True)
class ToolHookResult:
    block_message: str | None = None
    updated_args: dict[str, Any] | None = None


@dataclass(slots=True)
class ToolHookContext:
    tool_name: str
    args: dict[str, Any]
    tool_call_id: str | None
    state: Any
    config: dict[str, Any]
    runtime: Any
    descriptor: Any | None = None

    @classmethod
    def from_request(
        cls,
        request: ToolCallRequest,
        *,
        descriptor: Any | None = None,
    ) -> ToolHookContext:
        runtime = request.runtime
        config = getattr(runtime, "config", None) or {}
        if isinstance(config, Mapping):
            config = dict(config)
        else:
            config = {}
        tool_call = request.tool_call
        args = tool_call.get("args") or {}
        return cls(
            tool_name=str(tool_call.get("name", "") or ""),
            args=dict(args) if isinstance(args, Mapping) else {},
            tool_call_id=tool_call.get("id"),
            state=request.state,
            config=config,
            runtime=runtime,
            descriptor=descriptor,
        )

    @property
    def source(self) -> str | None:
        return self._descriptor_attr("source")

    @property
    def group(self) -> str | None:
        return self._descriptor_attr("group")

    @property
    def risk_level(self) -> str | None:
        return self._descriptor_attr("risk_level")

    @property
    def read_only(self) -> bool | None:
        value = self._descriptor_attr("read_only")
        return None if value is None else bool(value)

    @property
    def requires_confirmation(self) -> bool:
        return bool(self._descriptor_attr("requires_confirmation"))

    def _descriptor_attr(self, name: str) -> Any:
        if self.descriptor is None:
            return None
        if isinstance(self.descriptor, Mapping):
            return self.descriptor.get(name)
        return getattr(self.descriptor, name, None)


PreToolHook = Callable[
    [ToolHookContext],
    ToolHookResult | None | Awaitable[ToolHookResult | None],
]
PostToolHook = Callable[
    [ToolHookContext, Any],
    ToolHookResult | None | Awaitable[ToolHookResult | None],
]
AsyncToolExecutor = Callable[[ToolCallRequest], Any]


class ToolHookRegistry:
    def __init__(
        self,
        descriptors_by_name: Mapping[str, Any] | None = None,
        background_task_manager: Any | None = None,
    ) -> None:
        self._descriptors_by_name = dict(descriptors_by_name or {})
        self._background_task_manager = background_task_manager
        self._pre_tool_use: list[PreToolHook] = []
        self._post_tool_use: list[PostToolHook] = []

    def register_pre_tool_use(self, hook: PreToolHook) -> None:
        self._pre_tool_use.append(hook)

    def register_post_tool_use(self, hook: PostToolHook) -> None:
        self._post_tool_use.append(hook)

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        execute: AsyncToolExecutor,
    ) -> Any:
        descriptor = self._descriptors_by_name.get(
            str(request.tool_call.get("name", "") or "")
        )
        if descriptor is None and request.tool is not None:
            from app.agent.tools.registry import describe_tool

            descriptor = describe_tool(request.tool)
        current_request = request
        context = ToolHookContext.from_request(
            current_request,
            descriptor=descriptor,
        )

        for hook in self._pre_tool_use:
            result = await self._maybe_await(hook(context))
            if result is None:
                continue
            if result.block_message is not None:
                return ToolMessage(
                    content=result.block_message,
                    name=context.tool_name,
                    tool_call_id=context.tool_call_id or "",
                )
            if result.updated_args is not None:
                tool_call = dict(current_request.tool_call)
                tool_call["args"] = result.updated_args
                current_request = current_request.override(tool_call=tool_call)
                context = ToolHookContext.from_request(
                    current_request,
                    descriptor=descriptor,
                )

        async def execute_with_post_hooks(request: ToolCallRequest) -> Any:
            output = await self._maybe_await(execute(request))
            for hook in self._post_tool_use:
                await self._maybe_await(hook(context, output))
            return output

        if (
            self._background_task_manager is not None
            and self._background_task_manager.should_run_background(
                context.tool_name,
                context.args,
            )
        ):
            return await self._background_task_manager.astart(
                current_request,
                execute_with_post_hooks,
            )

        return await execute_with_post_hooks(current_request)

    async def _maybe_await(self, value: Any) -> Any:
        if inspect.isawaitable(value):
            return await value
        return value
