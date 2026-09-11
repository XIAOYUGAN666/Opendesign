from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.project_runtime.types import (
    ProjectRuntimeBinding,
    ProjectRuntimeThread,
    ResolvedProjectRuntime,
)


class ProjectRuntimeResolutionError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


class ProjectThreadReader(Protocol):
    async def get_project_thread(self, thread_id: UUID) -> ProjectRuntimeThread: ...


class ProjectBindingReader(Protocol):
    async def get_runtime_binding(
        self,
        project_id: UUID,
        workspace_binding_version: int,
    ) -> ProjectRuntimeBinding: ...


class ProjectRuntimeResolver:
    def __init__(
        self,
        thread_client: ProjectThreadReader,
        api_client: ProjectBindingReader,
    ) -> None:
        self._thread_client = thread_client
        self._api_client = api_client

    async def resolve(self, thread_id: UUID) -> ResolvedProjectRuntime:
        thread = await self._thread_client.get_project_thread(thread_id)
        metadata = thread.metadata
        binding = await self._api_client.get_runtime_binding(
            metadata.project_id,
            metadata.workspace_binding_version,
        )
        if (
            binding.project_id != metadata.project_id
            or binding.workspace_binding_version != metadata.workspace_binding_version
        ):
            raise ProjectRuntimeResolutionError("WORKSPACE_BINDING_CHANGED")
        return ResolvedProjectRuntime(thread=thread, binding=binding)
