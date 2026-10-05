from __future__ import annotations

from uuid import uuid4

import pytest

from app.workspace_runtime.resolver import WorkspaceRuntimeResolutionError, WorkspaceRuntimeResolver
from app.workspace_runtime.types import (
    WorkspaceRuntimeBinding,
    WorkspaceRuntimeThread,
    WorkspaceRuntimeThreadMetadata,
)


class _ThreadClient:
    def __init__(self, thread: WorkspaceRuntimeThread) -> None:
        self.thread = thread
        self.calls = 0

    async def get_workspace_thread(self, thread_id):
        self.calls += 1
        assert thread_id == self.thread.thread_id
        return self.thread


class _ApiClient:
    def __init__(self, binding: WorkspaceRuntimeBinding) -> None:
        self.binding = binding
        self.calls = 0

    async def get_runtime_binding(self, workspace_id, workspace_binding_version):
        self.calls += 1
        assert workspace_id == self.binding.workspace_id
        assert workspace_binding_version == 2
        return self.binding


@pytest.mark.asyncio
async def test_resolver_requires_thread_and_api_workspace_identity_to_match_before_any_lease() -> None:
    workspace_id = uuid4()
    thread = WorkspaceRuntimeThread(
        thread_id=uuid4(),
        metadata=WorkspaceRuntimeThreadMetadata(
            graph_id="agent",
            workspace_id=workspace_id,
            workspace_binding_version=2,
        ),
    )
    api = _ApiClient(
        WorkspaceRuntimeBinding(
            workspace_id=workspace_id,
            workspace_binding_version=3,
            workspace_status="active",
            binding_availability="available",
            sync_policy_version=1,
        )
    )
    resolver = WorkspaceRuntimeResolver(_ThreadClient(thread), api)

    with pytest.raises(WorkspaceRuntimeResolutionError) as raised:
        await resolver.resolve(thread.thread_id)

    assert raised.value.category == "WORKSPACE_BINDING_CHANGED"
    assert api.calls == 1
