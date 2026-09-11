from __future__ import annotations

from uuid import uuid4

import pytest

from app.project_runtime.resolver import ProjectRuntimeResolutionError, ProjectRuntimeResolver
from app.project_runtime.types import (
    ProjectRuntimeBinding,
    ProjectRuntimeThread,
    ProjectRuntimeThreadMetadata,
)


class _ThreadClient:
    def __init__(self, thread: ProjectRuntimeThread) -> None:
        self.thread = thread
        self.calls = 0

    async def get_project_thread(self, thread_id):
        self.calls += 1
        assert thread_id == self.thread.thread_id
        return self.thread


class _ApiClient:
    def __init__(self, binding: ProjectRuntimeBinding) -> None:
        self.binding = binding
        self.calls = 0

    async def get_runtime_binding(self, project_id, workspace_binding_version):
        self.calls += 1
        assert project_id == self.binding.project_id
        assert workspace_binding_version == 2
        return self.binding


@pytest.mark.asyncio
async def test_resolver_requires_thread_and_api_project_identity_to_match_before_any_lease() -> None:
    project_id = uuid4()
    thread = ProjectRuntimeThread(
        thread_id=uuid4(),
        metadata=ProjectRuntimeThreadMetadata(
            graph_id="agent",
            project_id=project_id,
            workspace_binding_version=2,
        ),
    )
    api = _ApiClient(
        ProjectRuntimeBinding(
            project_id=project_id,
            workspace_binding_version=3,
            project_status="active",
            binding_availability="available",
            sync_policy_version=1,
        )
    )
    resolver = ProjectRuntimeResolver(_ThreadClient(thread), api)

    with pytest.raises(ProjectRuntimeResolutionError) as raised:
        await resolver.resolve(thread.thread_id)

    assert raised.value.category == "WORKSPACE_BINDING_CHANGED"
    assert api.calls == 1
