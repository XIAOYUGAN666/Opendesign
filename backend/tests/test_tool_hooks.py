from __future__ import annotations

import asyncio
from types import SimpleNamespace

from langchain_core.messages import ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.prebuilt.tool_node import ToolCallRequest

from app.agent.tools.hooks import ToolHookContext, ToolHookRegistry, ToolHookResult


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


def test_cwd_hook_forces_cwd_aware_tools_into_execution_worktree(tmp_path):
    from app.agent.runtime.execution_context import WorktreeCwdHook

    registry = ToolHookRegistry()
    calls: list[dict] = []
    worktree_cwd = tmp_path / "worktrees" / "feature-a"
    wrong_cwd = tmp_path / "main"

    async def execute(request: ToolCallRequest) -> ToolMessage:
        calls.append(request.tool_call["args"])
        return ToolMessage(
            content=f"ran in {request.tool_call['args']['cwd']}",
            name=request.tool_call["name"],
            tool_call_id=request.tool_call["id"],
        )

    registry.register_pre_tool_use(WorktreeCwdHook().pre_tool_use)

    result = asyncio.run(
        registry.awrap_tool_call(
            _request(
                name="local_shell",
                args={"command": "pytest", "cwd": str(wrong_cwd)},
                state={"execution_cwd": str(worktree_cwd)},
            ),
            execute,
        )
    )

    assert result.content == f"ran in {worktree_cwd}"
    assert calls == [{"command": "pytest", "cwd": str(worktree_cwd)}]
