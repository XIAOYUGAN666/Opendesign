from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.workspace_runtime.types import (
    WorkspaceRuntimeBinding,
    WorkspaceRuntimeThread,
    ResolvedWorkspaceRuntime,
)


class WorkspaceRuntimeResolutionError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


class WorkspaceThreadReader(Protocol):
    async def get_workspace_thread(self, thread_id: UUID) -> WorkspaceRuntimeThread: ...


class WorkspaceBindingReader(Protocol):
    async def get_runtime_binding(
        self,
        workspace_id: UUID,
        workspace_binding_version: int,
    ) -> WorkspaceRuntimeBinding: ...


class WorkspaceRuntimeResolver:
    def __init__(
        self,
        thread_client: WorkspaceThreadReader,
        api_client: WorkspaceBindingReader,
    ) -> None:
        self._thread_client = thread_client
        self._api_client = api_client

    async def resolve(self, thread_id: UUID) -> ResolvedWorkspaceRuntime:
        thread = await self._thread_client.get_workspace_thread(thread_id)
        metadata = thread.metadata
        binding = await self._api_client.get_runtime_binding(
            metadata.workspace_id,
            metadata.workspace_binding_version,
        )
        if (
            binding.workspace_id != metadata.workspace_id
            or binding.workspace_binding_version != metadata.workspace_binding_version
        ):
            raise WorkspaceRuntimeResolutionError("WORKSPACE_BINDING_CHANGED")
        return ResolvedWorkspaceRuntime(thread=thread, binding=binding)
