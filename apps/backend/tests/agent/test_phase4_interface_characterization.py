from __future__ import annotations

import inspect
from typing import cast

from deepagents import FilesystemPermission, create_deep_agent
from e2b import AsyncSandbox
from langchain.agents.middleware import HumanInTheLoopMiddleware, TodoListMiddleware
from deepagents.middleware.filesystem import FilesystemMiddleware
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_e2b import AsyncE2BSandbox

from src.agent.graphs.permissions import create_permissions_param


class ToolCapturingFakeModel(FakeMessagesListChatModel):
    captured_tools: list[object] = []

    def bind_tools(self, tools, **kwargs):
        type(self).captured_tools = list(tools)
        return self


def _schema_properties(tool: object) -> set[str]:
    schema = getattr(tool, "args_schema")
    return set(schema.model_json_schema()["properties"])


def test_sandbox_file_and_execute_tools_keep_the_phase4_public_contract() -> None:
    """Changing a built-in name or argument key invalidates Phase 4 policy input."""

    ToolCapturingFakeModel.captured_tools = []
    backend = AsyncE2BSandbox(sandbox=cast(AsyncSandbox, object()))
    graph = create_deep_agent(
        model=ToolCapturingFakeModel(responses=[AIMessage(content="done")]),
        backend=backend,
        middleware=[
            FilesystemMiddleware(
                backend=backend,
                tools=["ls", "read_file", "write_file", "edit_file", "glob", "grep", "execute"],
            ),
            TodoListMiddleware(),
        ],
    )

    graph.invoke({"messages": [{"role": "user", "content": "probe"}]})

    schemas = {
        tool.name: _schema_properties(tool)
        for tool in ToolCapturingFakeModel.captured_tools
    }
    assert set(schemas) == {
        "ls",
        "read_file",
        "write_file",
        "edit_file",
        "glob",
        "grep",
        "execute",
        "write_todos",
        "task",
    }
    assert {"path"} <= schemas["ls"]
    assert {"file_path"} <= schemas["read_file"]
    assert {"file_path", "content"} <= schemas["write_file"]
    assert {"file_path", "old_string", "new_string", "replace_all"} <= schemas[
        "edit_file"
    ]
    assert {"path", "pattern"} <= schemas["glob"]
    assert {"path", "pattern", "glob", "output_mode"} <= schemas["grep"]
    assert {"command", "timeout"} <= schemas["execute"]


def test_hitl_decisions_and_permission_scope_keep_the_phase4_boundary() -> None:
    """Phase 4 may map only LangChain's official decision vocabulary."""

    assert "interrupt_on" in inspect.signature(HumanInTheLoopMiddleware).parameters
    middleware = HumanInTheLoopMiddleware(
        interrupt_on={
            "fixture": {
                "allowed_decisions": ["approve", "edit", "reject"],
            }
        }
    )
    assert middleware is not None

    permissions = create_permissions_param()
    assert all(isinstance(permission, FilesystemPermission) for permission in permissions)
    assert [permission.operations for permission in permissions] == [["write"]]
    assert [permission.paths for permission in permissions] == [
        ["/skills/**", "/memories/**"]
    ]
