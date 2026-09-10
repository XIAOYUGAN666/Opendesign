from __future__ import annotations

import inspect

from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, StateBackend, StoreBackend
from e2b import AsyncSandbox
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_e2b import AsyncE2BSandbox
from langgraph_sdk import get_client, get_sync_client
from langgraph_sdk.runtime import ServerRuntime


def test_deep_agent_accepts_official_backend_and_middleware_extensions() -> None:
    parameters = inspect.signature(create_deep_agent).parameters
    assert "backend" in parameters
    assert "middleware" in parameters
    assert "skills" in parameters
    assert "memory" in parameters
    assert "subagents" in parameters
    assert CompositeBackend and StateBackend and StoreBackend


def test_async_e2b_surface_is_available_without_private_imports() -> None:
    assert inspect.iscoroutinefunction(AsyncE2BSandbox.aexecute)
    assert inspect.iscoroutinefunction(AsyncE2BSandbox.aupload_files)
    assert inspect.iscoroutinefunction(AsyncE2BSandbox.adownload_files)
    create_parameters = inspect.signature(AsyncSandbox.create).parameters
    assert "allow_internet_access" in create_parameters
    assert all(
        callable(getattr(AsyncSandbox, name))
        for name in ("create", "connect", "is_running", "kill", "update_network")
    )
    pending = AsyncSandbox.connect(
        "phase0-no-network", api_key="fixture-not-a-real-key"
    )
    try:
        assert inspect.isawaitable(pending)
    finally:
        pending.close()


def test_server_runtime_and_public_sdk_are_importable() -> None:
    assert ServerRuntime is not None
    assert callable(get_client)
    assert callable(get_sync_client)
    assert "interrupt_on" in inspect.signature(HumanInTheLoopMiddleware).parameters
