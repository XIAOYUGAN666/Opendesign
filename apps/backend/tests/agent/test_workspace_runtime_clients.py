from __future__ import annotations

from uuid import uuid4

import httpx
import pytest

from src.agent.workspace.api_server_client import ApiServerWorkspaceClient
from src.agent.workspace.environment import load_workspace_control_environment
from src.agent.workspace.thread_client import AgentRuntimeThreadClient
from src.agent.workspace.types import WorkspaceRuntimeClientError


def _environment():
    return load_workspace_control_environment(
        {
            "API_SERVER_URL": "http://127.0.0.1:8124",
            "API_SERVER_AGENT_TOKEN": "agent-api-secret",
            "AGENT_SERVER_URL": "http://127.0.0.1:8123",
            "AGENT_SERVER_RUNTIME_TOKEN": "runtime-secret",
        }
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("unowned_field", [False, True])
async def test_thread_client_accepts_agent_schema_metadata_but_rejects_unowned_fields(
    unowned_field: bool,
) -> None:
    from src.agent.runtime.run_config import GRAPH_SCHEMA_VERSION

    thread_id = uuid4()
    metadata = {
        "graph_id": "agent",
        "workspace_id": str(uuid4()),
        "workspace_binding_version": 1,
        "graph_schema_version": GRAPH_SCHEMA_VERSION,
        "archived": False,
        "title": "Native plugin acceptance",
    }
    if unowned_field:
        metadata["privatePath"] = "must-not-cross-boundary"

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"thread_id": str(thread_id), "metadata": metadata}
        )

    client = AgentRuntimeThreadClient(
        _environment(), transport=httpx.MockTransport(handler)
    )
    if unowned_field:
        with pytest.raises(WorkspaceRuntimeClientError) as failure:
            await client.get_workspace_thread(thread_id)
        assert failure.value.category == "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
    else:
        thread = await client.get_workspace_thread(thread_id)
        assert thread.metadata.graph_schema_version == GRAPH_SCHEMA_VERSION


@pytest.mark.asyncio
async def test_thread_client_uses_only_the_runtime_bearer_and_exact_loopback_thread_path() -> None:
    thread_id = uuid4()
    assistant_id = uuid4()
    observed: dict[str, str] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        observed["url"] = str(request.url)
        observed["authorization"] = request.headers.get("authorization", "")
        return httpx.Response(
            200,
            json={
                "thread_id": str(thread_id),
                "metadata": {
                    "graph_id": "agent",
                    "workspace_id": str(uuid4()),
                    "workspace_binding_version": 1,
                    "assistant_id": str(assistant_id),
                },
                "created_at": "2026-09-11T00:00:00Z",
            },
        )

    client = AgentRuntimeThreadClient(_environment(), transport=httpx.MockTransport(handler))
    thread = await client.get_workspace_thread(thread_id)

    assert thread.thread_id == thread_id
    assert thread.metadata.assistant_id == assistant_id
    assert observed == {
        "url": f"http://127.0.0.1:8123/threads/{thread_id}",
        "authorization": "Bearer runtime-secret",
    }


@pytest.mark.asyncio
async def test_thread_binding_read_accepts_chat_state_larger_than_metadata_budget() -> (
    None
):
    thread_id = uuid4()
    workspace_id = uuid4()

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "thread_id": str(thread_id),
                "metadata": {
                    "graph_id": "agent",
                    "workspace_id": str(workspace_id),
                    "workspace_binding_version": 1,
                },
                "values": {"messages": [{"content": "history" * 10000}]},
            },
        )

    client = AgentRuntimeThreadClient(
        _environment(), transport=httpx.MockTransport(handler)
    )
    thread = await client.get_workspace_thread(thread_id)
    assert thread.thread_id == thread_id
    assert thread.metadata.workspace_id == workspace_id
    assert not hasattr(thread, "values")


@pytest.mark.asyncio
@pytest.mark.parametrize("oversized_field", ["metadata", "values"])
async def test_thread_binding_read_retains_separate_metadata_and_wire_budgets(
    oversized_field: str,
) -> None:
    thread_id = uuid4()
    metadata = {
        "graph_id": "agent",
        "workspace_id": str(uuid4()),
        "workspace_binding_version": 1,
    }
    payload = {"thread_id": str(thread_id), "metadata": metadata, "values": {}}
    if oversized_field == "metadata":
        metadata["title"] = "x" * (64 * 1024)
    else:
        payload["values"] = {"messages": [{"content": "x" * (8 * 1024 * 1024)}]}

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    client = AgentRuntimeThreadClient(
        _environment(), transport=httpx.MockTransport(handler)
    )
    with pytest.raises(WorkspaceRuntimeClientError) as failure:
        await client.get_workspace_thread(thread_id)
    assert failure.value.category == "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"


@pytest.mark.asyncio
async def test_api_client_uses_exact_internal_binding_path_and_rejects_unknown_payloads() -> None:
    workspace_id = uuid4()
    observed: dict[str, str] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        observed["url"] = str(request.url)
        observed["authorization"] = request.headers.get("authorization", "")
        return httpx.Response(
            200,
            json={
                "workspaceId": str(workspace_id),
                "workspaceBindingVersion": 2,
                "workspaceStatus": "active",
                "bindingAvailability": "available",
                "rawPath": "must-be-rejected",
            },
        )

    client = ApiServerWorkspaceClient(_environment(), transport=httpx.MockTransport(handler))
    with pytest.raises(WorkspaceRuntimeClientError) as raised:
        await client.get_runtime_binding(workspace_id, 2)

    assert raised.value.category == "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
    assert observed == {
        "url": f"http://127.0.0.1:8124/api/internal/v1/workspaces/{workspace_id}/runtime-binding?bindingVersion=2",
        "authorization": "Bearer agent-api-secret",
    }
