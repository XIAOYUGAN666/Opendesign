from __future__ import annotations

import asyncio
import inspect
import time
import uuid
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

    @property
    def profile(self) -> str | None:
        value = self._descriptor_attr("profile")
        if value is None:
            value = self.args.get("_profile")
        if value is None:
            return None
        text = str(value).strip()
        return text or None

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
        mcp_audit_store: Any | None = None,
    ) -> None:
        self._descriptors_by_name = dict(descriptors_by_name or {})
        self._background_task_manager = background_task_manager
        self._mcp_audit_store = mcp_audit_store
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
        audit_started_at: float | None = None
        audit_call_id = context.tool_call_id or f"{context.tool_name}:{uuid.uuid4().hex}"
        if self._mcp_audit_store is not None and self._is_mcp_context(context):
            thread_id, run_id = self._audit_context_ids(context)
            if await self._record_mcp_audit(
                "record_started",
                thread_id=thread_id,
                run_id=run_id,
                call_id=audit_call_id,
                connector_id=self._mcp_connector_id(context),
                tool_name=context.tool_name,
                canonical_name=context.tool_name,
                profile=context.profile,
                risk_level=context.risk_level or "high",
                args=context.args,
                approval_status=(
                    "approved" if context.requires_confirmation else "not_required"
                ),
            ):
                audit_started_at = time.perf_counter()

        for hook in self._pre_tool_use:
            result = await self._maybe_await(hook(context))
            if result is None:
                continue
            if result.block_message is not None:
                blocked = ToolMessage(
                    content=result.block_message,
                    name=context.tool_name,
                    tool_call_id=context.tool_call_id or "",
                )
                if self._mcp_audit_store is not None and audit_started_at is not None:
                    await self._record_mcp_audit(
                        "record_finished",
                        call_id=audit_call_id,
                        output=blocked.content,
                        duration_ms=int((time.perf_counter() - audit_started_at) * 1000),
                    )
                return blocked
            if result.updated_args is not None:
                tool_call = dict(current_request.tool_call)
                tool_call["args"] = result.updated_args
                current_request = current_request.override(tool_call=tool_call)
                context = ToolHookContext.from_request(
                    current_request,
                    descriptor=descriptor,
                )

        async def execute_with_post_hooks(request: ToolCallRequest) -> Any:
            try:
                output = await self._maybe_await(execute(request))
                for hook in self._post_tool_use:
                    await self._maybe_await(hook(context, output))
            except Exception as exc:
                if self._mcp_audit_store is not None and audit_started_at is not None:
                    await self._record_mcp_audit(
                        "record_error",
                        call_id=audit_call_id,
                        error=str(exc),
                        duration_ms=int((time.perf_counter() - audit_started_at) * 1000),
                    )
                raise
            if self._mcp_audit_store is not None and audit_started_at is not None:
                await self._record_mcp_audit(
                    "record_finished",
                    call_id=audit_call_id,
                    output=getattr(output, "content", output),
                    duration_ms=int((time.perf_counter() - audit_started_at) * 1000),
                )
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

    def _audit_context_ids(self, context: ToolHookContext) -> tuple[str | None, str | None]:
        configurable = context.config.get("configurable") or {}
        metadata = context.config.get("metadata") or {}
        thread_id = None
        run_id = None
        if isinstance(configurable, Mapping):
            thread_id = configurable.get("thread_id")
            run_id = configurable.get("run_id")
        if isinstance(metadata, Mapping):
            thread_id = thread_id or metadata.get("thread_id")
            run_id = metadata.get("run_id") or run_id
        run_id = run_id or context.config.get("run_id")
        return (
            str(thread_id) if thread_id is not None else None,
            str(run_id) if run_id is not None else None,
        )

    def _is_mcp_context(self, context: ToolHookContext) -> bool:
        return context.source == "mcp" or context.tool_name.startswith("mcp__")

    def _mcp_connector_id(self, context: ToolHookContext) -> str:
        if context.group:
            return context.group
        parts = context.tool_name.split("__", 2)
        if len(parts) == 3 and parts[1]:
            return parts[1]
        return ""

    async def _record_mcp_audit(self, method_name: str, **kwargs: Any) -> bool:
        if self._mcp_audit_store is None:
            return False
        try:
            await asyncio.to_thread(getattr(self._mcp_audit_store, method_name), **kwargs)
        except Exception:
            return False
        return True

    async def _maybe_await(self, value: Any) -> Any:
        if inspect.isawaitable(value):
            return await value
        return value
