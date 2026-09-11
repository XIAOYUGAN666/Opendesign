from __future__ import annotations

from uuid import uuid4

import httpx
import pytest

from app.project_runtime.api_server_client import ApiServerProjectClient
from app.project_runtime.environment import load_project_runtime_environment
from app.project_runtime.thread_client import AgentRuntimeThreadClient
from app.project_runtime.types import ProjectRuntimeClientError


def _environment():
    return load_project_runtime_environment(
        {
            "API_SERVER_URL": "http://127.0.0.1:8124",
            "API_SERVER_AGENT_TOKEN": "agent-api-secret",
            "AGENT_SERVER_URL": "http://127.0.0.1:8123",
            "AGENT_SERVER_RUNTIME_TOKEN": "runtime-secret",
            "E2B_API_KEY": "e2b-secret",
        }
    )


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
                    "project_id": str(uuid4()),
                    "workspace_binding_version": 1,
                    "assistant_id": str(assistant_id),
                },
                "created_at": "2026-09-11T00:00:00Z",
            },
        )

    client = AgentRuntimeThreadClient(_environment(), transport=httpx.MockTransport(handler))
    thread = await client.get_project_thread(thread_id)

    assert thread.thread_id == thread_id
    assert thread.metadata.assistant_id == assistant_id
    assert observed == {
        "url": f"http://127.0.0.1:8123/threads/{thread_id}",
        "authorization": "Bearer runtime-secret",
    }


@pytest.mark.asyncio
async def test_api_client_uses_exact_internal_binding_path_and_rejects_unknown_payloads() -> None:
    project_id = uuid4()
    observed: dict[str, str] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        observed["url"] = str(request.url)
        observed["authorization"] = request.headers.get("authorization", "")
        return httpx.Response(
            200,
            json={
                "projectId": str(project_id),
                "workspaceBindingVersion": 2,
                "projectStatus": "active",
                "bindingAvailability": "available",
                "syncPolicyVersion": 1,
                "rawPath": "must-be-rejected",
            },
        )

    client = ApiServerProjectClient(_environment(), transport=httpx.MockTransport(handler))
    with pytest.raises(ProjectRuntimeClientError) as raised:
        await client.get_runtime_binding(project_id, 2)

    assert raised.value.category == "PROJECT_RUNTIME_CONTRACT_VIOLATION"
    assert observed == {
        "url": f"http://127.0.0.1:8124/api/internal/v1/projects/{project_id}/runtime-binding?bindingVersion=2",
        "authorization": "Bearer agent-api-secret",
    }


@pytest.mark.asyncio
async def test_api_client_pages_snapshot_metadata_and_reads_only_bounded_raw_content() -> None:
    snapshot_id = uuid4()
    entry_id = uuid4()
    observed: list[tuple[str, str]] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        observed.append((request.method, str(request.url)))
        if request.method == "GET" and request.url.path.endswith("/files"):
            return httpx.Response(
                200,
                json={
                    "schemaVersion": 1,
                    "snapshotId": str(snapshot_id),
                    "manifestDigest": "a" * 64,
                    "items": [
                        {
                            "entryId": str(entry_id),
                            "relativePath": "src/main.py",
                            "sizeBytes": 3,
                            "sha256": "b" * 64,
                        }
                    ],
                    "nextCursor": None,
                },
            )
        return httpx.Response(
            200,
            content=b"abc",
            headers={"content-length": "3", "etag": '"' + "b" * 64 + '"'},
        )

    client = ApiServerProjectClient(_environment(), transport=httpx.MockTransport(handler))
    page = await client.list_snapshot_entries(snapshot_id, 0)
    content = await client.read_snapshot_entry(snapshot_id, entry_id)

    assert page.entries[0].relative_path == "src/main.py"
    assert content == b"abc"
    assert observed == [
        ("GET", f"http://127.0.0.1:8124/api/internal/v1/workspace-snapshots/{snapshot_id}/files?cursor=0"),
        ("GET", f"http://127.0.0.1:8124/api/internal/v1/workspace-snapshots/{snapshot_id}/files/{entry_id}"),
    ]


@pytest.mark.asyncio
async def test_api_client_stages_mapped_content_and_never_serializes_result_bytes_as_json() -> None:
    lease_id = uuid4()
    snapshot_id = uuid4()
    client_operation_id = uuid4()
    server_operation_id = uuid4()
    changeset_id = uuid4()
    observed: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        observed.append(request)
        if request.method == "POST" and request.url.path.endswith("/changesets"):
            return httpx.Response(
                200,
                json={
                    "schemaVersion": 1,
                    "changesetId": str(changeset_id),
                    "leaseId": str(lease_id),
                    "snapshotId": str(snapshot_id),
                    "sandboxGeneration": 1,
                    "state": "staging",
                    "expiresAt": None,
                    "operations": [
                        {
                            "clientOperationId": str(client_operation_id),
                            "operationId": str(server_operation_id),
                            "contentRequired": True,
                        }
                    ],
                },
            )
        return httpx.Response(
            200,
            json={
                "schemaVersion": 1,
                "changesetId": str(changeset_id),
                "leaseId": str(lease_id),
                "snapshotId": str(snapshot_id),
                "sandboxGeneration": 1,
                "state": "ready",
                "expiresAt": None,
                "operations": [],
            },
        )

    from app.project_runtime.session import WorkspaceStageOperation

    client = ApiServerProjectClient(_environment(), transport=httpx.MockTransport(handler))
    staged_changeset_id, operation_ids = await client.stage_workspace_changeset(
        lease_id,
        snapshot_id=snapshot_id,
        sandbox_generation=1,
        operations=(
            WorkspaceStageOperation(
                client_operation_id=client_operation_id,
                kind="add",
                relative_path="result.bin",
                baseline_sha256=None,
                result_sha256="a" * 64,
                size_bytes=3,
            ),
        ),
    )
    await client.upload_workspace_changeset_content(
        staged_changeset_id, operation_ids[client_operation_id], b"\x00\xffx"
    )

    assert observed[0].url.path == f"/api/internal/v1/workspace-run-leases/{lease_id}/changesets"
    assert observed[1].headers["content-type"] == "application/octet-stream"
    assert observed[1].content == b"\x00\xffx"
