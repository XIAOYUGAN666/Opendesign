from __future__ import annotations

import asyncio
from types import SimpleNamespace

from blockbuster import blockbuster_ctx
from langchain_core.messages import ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.prebuilt.tool_node import ToolCallRequest

from app.agent.tools.hooks import ToolHookContext, ToolHookRegistry, ToolHookResult
from app.mcp_runtime.audit import McpAuditStore


def _request(
    *,
    name: str = "mcp__design__create_member",
    args: dict | None = None,
    config: dict | None = None,
    state: dict | None = None,
) -> ToolCallRequest:
    tool = StructuredTool.from_function(
        func=lambda member_id: f"created {member_id}",
        name=name,
        description="Create member data",
    )
    return ToolCallRequest(
        tool_call={
            "name": name,
            "args": args or {"member_id": 7},
            "id": "tool-call-1",
        },
        tool=tool,
        state=state or {"mcp_enabled_servers": ["design"]},
        runtime=SimpleNamespace(config=config or {}, context={}, store=None),
    )


def test_pre_tool_hook_can_block_tool_execution():
    registry = ToolHookRegistry()
    calls: list[dict] = []

    async def execute(request: ToolCallRequest) -> ToolMessage:
        calls.append(request.tool_call["args"])
        return ToolMessage(
            content="executed",
            name=request.tool_call["name"],
            tool_call_id=request.tool_call["id"],
        )

    registry.register_pre_tool_use(
        lambda context: ToolHookResult(block_message="blocked by hook")
    )

    result = asyncio.run(registry.awrap_tool_call(_request(), execute))

    assert isinstance(result, ToolMessage)
    assert result.content == "blocked by hook"
    assert result.name == "mcp__design__create_member"
    assert result.tool_call_id == "tool-call-1"
    assert calls == []


def test_pre_tool_hook_can_edit_tool_args_before_execution():
    registry = ToolHookRegistry()
    calls: list[dict] = []

    async def execute(request: ToolCallRequest) -> ToolMessage:
        calls.append(request.tool_call["args"])
        return ToolMessage(
            content=f"created {request.tool_call['args']['member_id']}",
            name=request.tool_call["name"],
            tool_call_id=request.tool_call["id"],
        )

    registry.register_pre_tool_use(
        lambda context: ToolHookResult(updated_args={"member_id": 11})
    )

    result = asyncio.run(registry.awrap_tool_call(_request(), execute))

    assert result.content == "created 11"
    assert calls == [{"member_id": 11}]


def test_post_tool_hook_receives_successful_tool_result():
    registry = ToolHookRegistry()
    seen: list[tuple[str, str]] = []

    async def post_hook(context: ToolHookContext, output: ToolMessage):
        seen.append((context.tool_name, str(output.content)))

    async def execute(request: ToolCallRequest) -> ToolMessage:
        return ToolMessage(
            content="created 7",
            name=request.tool_call["name"],
            tool_call_id=request.tool_call["id"],
        )

    registry.register_post_tool_use(post_hook)

    result = asyncio.run(registry.awrap_tool_call(_request(), execute))

    assert result.content == "created 7"
    assert seen == [("mcp__design__create_member", "created 7")]


def test_tool_hook_registry_records_mcp_audit_without_blocking_event_loop(tmp_path):
    store = McpAuditStore(tmp_path / "audit.sqlite")
    registry = ToolHookRegistry(
        descriptors_by_name={
            "mcp__design__create_member": SimpleNamespace(
                source="mcp",
                group="design",
                risk_level="read",
                requires_confirmation=False,
                profile="default",
            )
        },
        mcp_audit_store=store,
    )

    async def execute(request: ToolCallRequest) -> ToolMessage:
        return ToolMessage(
            content='{"status": "ok"}',
            name=request.tool_call["name"],
            tool_call_id=request.tool_call["id"],
        )

    async def run():
        with blockbuster_ctx():
            return await registry.awrap_tool_call(
                _request(
                    config={
                        "configurable": {"thread_id": "thread-nonblocking"},
                        "metadata": {"run_id": "run-nonblocking"},
                    }
                ),
                execute,
            )

    result = asyncio.run(run())
    rows = store.query(thread_id="thread-nonblocking")

    assert result.content == '{"status": "ok"}'
    assert len(rows) == 1
    assert rows[0]["status"] == "finished"
    assert rows[0]["run_id"] == "run-nonblocking"
    assert rows[0]["connector_id"] == "design"


def test_cwd_hook_forces_cwd_aware_tools_into_execution_cwd(tmp_path):
    from app.agent.runtime.execution_context import ExecutionCwdHook

    registry = ToolHookRegistry()
    calls: list[dict] = []
    execution_cwd = tmp_path / "execution"
    wrong_cwd = tmp_path / "main"

    async def execute(request: ToolCallRequest) -> ToolMessage:
        calls.append(request.tool_call["args"])
        return ToolMessage(
            content=f"ran in {request.tool_call['args']['cwd']}",
            name=request.tool_call["name"],
            tool_call_id=request.tool_call["id"],
        )

    registry.register_pre_tool_use(ExecutionCwdHook().pre_tool_use)

    result = asyncio.run(
        registry.awrap_tool_call(
            _request(
                name="local_shell",
                args={"command": "pytest", "cwd": str(wrong_cwd)},
                state={"execution_cwd": str(execution_cwd)},
            ),
            execute,
        )
    )

    assert result.content == f"ran in {execution_cwd}"
    assert calls == [{"command": "pytest", "cwd": str(execution_cwd)}]
