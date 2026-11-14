from __future__ import annotations

import logging
from typing import cast

from blockbuster import blockbuster_ctx
from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from e2b import AsyncSandbox
from langchain_e2b import AsyncE2BSandbox
import pytest

from app.agent.params import assemble_agent_params
from app.agent.params.backend import create_backend_param
from app.agent.params.memory import MEMORIES_MOUNT
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.skills.paths import SKILLS_MOUNT
from app.workspace_runtime.sandbox.e2b import create_execution_backend


def test_workspace_execution_backend_uses_the_official_async_e2b_adapter() -> None:
    remote = cast(AsyncSandbox, object())

    backend = create_execution_backend(remote)
    composite = create_backend_param(sandbox=remote)

    assert isinstance(backend, AsyncE2BSandbox)
    assert isinstance(composite, CompositeBackend)
    assert composite.default.__class__ is AsyncE2BSandbox
    assert set(composite.routes) == {
        SKILLS_MOUNT,
        MEMORIES_MOUNT,
        "/large_tool_results/",
        "/conversation_history/",
    }
    assert isinstance(composite.routes[SKILLS_MOUNT], FilesystemBackend)
    assert isinstance(composite.routes[MEMORIES_MOUNT], FilesystemBackend)
    assert isinstance(composite.routes["/large_tool_results/"], StateBackend)
    assert isinstance(composite.routes["/conversation_history/"], StateBackend)


def test_introspection_backend_keeps_the_existing_state_default() -> None:
    composite = create_backend_param()

    assert isinstance(composite.default, StateBackend)


@pytest.mark.asyncio
async def test_backend_factory_does_not_resolve_local_routes_on_the_event_loop() -> None:
    with blockbuster_ctx():
        composite = create_backend_param()

    assert isinstance(composite.routes[SKILLS_MOUNT], FilesystemBackend)
    assert isinstance(composite.routes[MEMORIES_MOUNT], FilesystemBackend)
    assert isinstance(composite.routes["/large_tool_results/"], StateBackend)
    assert isinstance(composite.routes["/conversation_history/"], StateBackend)


def test_offline_workspace_graph_keeps_only_sandbox_compatible_subagents(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    remote = cast(AsyncSandbox, object())
    params = assemble_agent_params(
        model_environment=ModelEnvironment(
            openai_api_key="openai-test",
            deepseek_api_key="deepseek-test",
        ),
        logger=logging.getLogger("offline-workspace-composition-test"),
        sandbox=remote,
        workspace_execution=True,
    )

    assert {tool.name for tool in params["tools"]} == {
        "web_search",
        "web_fetch",
        "read_tool_result",
    }
    assert [child["name"] for child in params["subagents"]] == [
        "general-purpose", "knowledge-researcher"
    ]
    # The official general-purpose agent inherits the parent's sandbox backend.
    assert "backend" not in params["subagents"][0]
    assert isinstance(params["backend"].default, AsyncE2BSandbox)
    assert create_deep_agent(**params) is not None
