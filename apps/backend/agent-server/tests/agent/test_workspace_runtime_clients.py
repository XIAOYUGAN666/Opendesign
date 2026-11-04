from __future__ import annotations

import json
from uuid import uuid4

import httpx
import pytest

from app.workspace_runtime.api_server_client import ApiServerWorkspaceClient
from app.workspace_runtime.environment import load_workspace_runtime_environment
from app.workspace_runtime.thread_client import AgentRuntimeThreadClient
from app.workspace_runtime.types import WorkspaceRuntimeClientError
from app.workspace_runtime.workspace_draft import DraftReference


def _task_payload(*, task_id, workspace_id, thread_id, binding_version=1, overlay_version=0):
    return {
        "schemaVersion": 1,
        "taskId": str(task_id),
        "workspaceId": str(workspace_id),
        "workspaceBindingId": str(uuid4()),
        "threadId": str(thread_id),
        "workspaceBindingVersion": binding_version,
        "baseSnapshotId": str(uuid4()),
        "workspaceRevision": 1,
        "manifestDigest": "a" * 64,
        "overlayVersion": overlay_version,
        "lastActivityAt": "2026-09-24T00:00:00Z",
        "expiresAt": "2026-10-01T00:00:00Z",
    }


def _environment():
    return load_workspace_runtime_environment(
        {
            "API_SERVER_URL": "http://127.0.0.1:8124",
            "API_SERVER_AGENT_TOKEN": "agent-api-secret",
            "AGENT_SERVER_URL": "http://127.0.0.1:8123",
            "AGENT_SERVER_RUNTIME_TOKEN": "runtime-secret",
            "E2B_API_KEY": "e2b-secret",
        }
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("unowned_field", [False, True])
async def test_thread_client_accepts_agent_schema_metadata_but_rejects_unowned_fields(
    unowned_field: bool,
) -> None:
    from app.agent.run_config import GRAPH_SCHEMA_VERSION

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
                "syncPolicyVersion": 1,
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


@pytest.mark.asyncio
async def test_api_client_reads_one_exact_run_lease_including_terminal_state() -> None:
    lease_id = uuid4()
    workspace_id = uuid4()
    thread_id = uuid4()
    observed: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        observed.append(request)
        return httpx.Response(
            200,
            json={
                "schemaVersion": 1,
                "leaseId": str(lease_id),
                "workspaceId": str(workspace_id),
                "threadId": str(thread_id),
                "runId": str(uuid4()),
                "workspaceBindingVersion": 2,
                "workspaceRevision": 3,
                "syncPolicyVersion": 1,
                "state": "completed",
                "heartbeatDeadline": None,
                "sandboxGeneration": 4,
            },
        )

    client = ApiServerWorkspaceClient(_environment(), transport=httpx.MockTransport(handler))
    lease = await client.get_workspace_run_lease(lease_id)

    assert lease.lease_id == lease_id
    assert lease.state == "completed"
    assert lease.sandbox_generation == 4
    assert observed[0].method == "GET"
    assert observed[0].url.path == f"/api/internal/v1/workspace-run-leases/{lease_id}"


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

    client = ApiServerWorkspaceClient(_environment(), transport=httpx.MockTransport(handler))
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

    from app.workspace_runtime.session import WorkspaceStageOperation

    client = ApiServerWorkspaceClient(_environment(), transport=httpx.MockTransport(handler))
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


@pytest.mark.asyncio
async def test_api_client_uses_thread_task_overlay_contract_and_validates_identity() -> None:
    workspace_id = uuid4()
    thread_id = uuid4()
    task_id = uuid4()
    lease_id = uuid4()
    entry_id = uuid4()
    logical_run_id = uuid4()
    client_operation_id = uuid4()
    server_operation_id = uuid4()
    stage_id = uuid4()
    observed: list[httpx.Request] = []
    task_payload = _task_payload(
        task_id=task_id,
        workspace_id=workspace_id,
        thread_id=thread_id,
        overlay_version=3,
    )

    async def handler(request: httpx.Request) -> httpx.Response:
        observed.append(request)
        path = request.url.path
        if request.method == "POST" and path.endswith("/workspace-tasks"):
            return httpx.Response(201, json=task_payload)
        if request.method == "GET" and path.endswith("/files"):
            return httpx.Response(
                200,
                json={
                    "schemaVersion": 1,
                    "taskId": str(task_id),
                    "overlayVersion": 3,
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
        if request.method == "GET" and path.endswith(str(entry_id)):
            return httpx.Response(200, content=b"abc", headers={"content-length": "3"})
        if request.method == "POST" and path.endswith("/overlay-stages"):
            body = __import__("json").loads(request.content)
            assert body["expectedOverlayVersion"] == 3
            assert body["logicalRunId"] == str(logical_run_id)
            assert body.get("leaseId") == str(lease_id)
            assert body["operations"][0]["kind"] == "add"
            return httpx.Response(
                201,
                json={
                    "schemaVersion": 1,
                    "stageId": str(stage_id),
                    "taskId": str(task_id),
                    "expectedOverlayVersion": 3,
                    "state": "staging",
                    "operations": [
                        {
                            "clientOperationId": str(client_operation_id),
                            "operationId": str(server_operation_id),
                            "contentRequired": True,
                        }
                    ],
                },
            )
        if request.method == "PUT":
            return httpx.Response(
                200,
                json={
                    "schemaVersion": 1,
                    "stageId": str(stage_id),
                    "taskId": str(task_id),
                    "expectedOverlayVersion": 3,
                    "state": "staging",
                    "operations": [],
                },
            )
        if path.endswith("/seal"):
            return httpx.Response(200, json={**task_payload, "overlayVersion": 4})
        if path.endswith("/commit"):
            return httpx.Response(200, content=b"null")
        raise AssertionError(f"unexpected request: {request.method} {path}")

    client = ApiServerWorkspaceClient(_environment(), transport=httpx.MockTransport(handler))
    task = await client.open_workspace_task(
        workspace_id=workspace_id,
        thread_id=thread_id,
        workspace_binding_version=1,
    )
    page = await client.list_workspace_task_entries(task_id, None)
    content = await client.read_workspace_task_entry(task_id, entry_id)
    from app.workspace_runtime.session import WorkspaceStageOperation

    stage, operation_map = await client.stage_workspace_task_overlay(
        task_id,
        lease_id=lease_id,
        expected_overlay_version=3,
        logical_run_id=logical_run_id,
        interrupt_id=None,
        operations=(
            WorkspaceStageOperation(
                client_operation_id=client_operation_id,
                kind="add",
                relative_path="src/main.py",
                baseline_sha256=None,
                result_sha256="b" * 64,
                size_bytes=3,
            ),
        ),
    )
    await client.upload_workspace_task_overlay_content(
        task_id, stage, operation_map[client_operation_id][0], b"abc"
    )
    sealed = await client.seal_workspace_task_overlay(task_id, stage)
    committed = await client.commit_workspace_task(
        task_id, lease_id=lease_id, expected_overlay_version=4
    )

    assert task.task_id == task_id
    assert page.overlay_version == 3
    assert page.entries[0].relative_path == "src/main.py"
    assert content == b"abc"
    assert operation_map[client_operation_id] == (server_operation_id, True)
    assert sealed.overlay_version == 4
    assert committed is None
    assert [request.method for request in observed] == ["POST", "GET", "GET", "POST", "PUT", "POST", "POST"]
    assert observed[4].headers["content-type"] == "application/octet-stream"
    assert observed[4].content == b"abc"


@pytest.mark.asyncio
async def test_api_client_rejects_workspace_task_for_another_thread() -> None:
    workspace_id = uuid4()
    thread_id = uuid4()

    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            201,
            json=_task_payload(
                task_id=uuid4(), workspace_id=workspace_id, thread_id=uuid4()
            ),
        )

    client = ApiServerWorkspaceClient(_environment(), transport=httpx.MockTransport(handler))
    with pytest.raises(WorkspaceRuntimeClientError) as raised:
        await client.open_workspace_task(
            workspace_id=workspace_id,
            thread_id=thread_id,
            workspace_binding_version=1,
        )
    assert raised.value.category == "WORKSPACE_RUNTIME_CONTRACT_VIOLATION"


@pytest.mark.asyncio
async def test_api_client_verifies_draft_reference_and_sends_it_with_commit() -> None:
    task_id = uuid4()
    logical_run_id = uuid4()
    lease_id = uuid4()
    reference = DraftReference(
        task_id=task_id,
        logical_run_id=logical_run_id,
        interrupt_id="approval-1",
        overlay_version=4,
    )
    observed: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        observed.append(request)
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    **reference.storage_value(),
                    "state": "sealed",
                },
            )
        return httpx.Response(200, content=b"null")

    client = ApiServerWorkspaceClient(_environment(), transport=httpx.MockTransport(handler))
    await client.get_workspace_task_draft(reference)
    assert await client.commit_workspace_task(
        task_id,
        lease_id=lease_id,
        expected_overlay_version=4,
        draft_reference=reference,
    ) is None

    assert observed[0].url.path.endswith(
        f"/workspace-tasks/{task_id}/drafts/{logical_run_id}/approval-1"
    )
    body = json.loads(observed[1].content)
    assert body["draftReference"] == reference.storage_value()


@pytest.mark.asyncio
@pytest.mark.parametrize("cleanup", [True, False])
async def test_exact_draft_abandon_preserves_owner_receipt_and_cleanup_status(cleanup):
    reference = DraftReference(
        task_id=uuid4(),
        logical_run_id=uuid4(),
        interrupt_id="approval-1",
        overlay_version=3,
    )

    async def handler(request):
        assert request.method == "POST"
        assert (
            request.url.path
            == f"/api/internal/v1/workspace-tasks/{reference.task_id}/drafts/abandon"
        )
        assert json.loads(request.content) == {
            "logicalRunId": str(reference.logical_run_id),
            "interruptId": reference.interrupt_id,
            "expectedOverlayVersion": 3,
        }
        return httpx.Response(
            200,
            json={
                **reference.storage_value(),
                "state": "abandoned",
                "cleanupComplete": cleanup,
            },
        )

    client = ApiServerWorkspaceClient(
        _environment(), transport=httpx.MockTransport(handler)
    )
    assert await client.abandon_workspace_task_draft(reference) is cleanup


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("overlayVersion", 4),
        ("cleanupComplete", "true"),
        ("state", "sealed"),
        ("taskId", str(uuid4())),
    ],
)
async def test_draft_abandon_rejects_nonexact_receipt(field, value):
    reference = DraftReference(
        task_id=uuid4(),
        logical_run_id=uuid4(),
        interrupt_id="approval-1",
        overlay_version=3,
    )

    async def handler(request):
        return httpx.Response(
            200,
            json={
                **reference.storage_value(),
                "state": "abandoned",
                "cleanupComplete": True,
                field: value,
            },
        )

    client = ApiServerWorkspaceClient(
        _environment(), transport=httpx.MockTransport(handler)
    )
    with pytest.raises(
        WorkspaceRuntimeClientError, match="WORKSPACE_RUNTIME_CONTRACT_VIOLATION"
    ):
        await client.abandon_workspace_task_draft(reference)
