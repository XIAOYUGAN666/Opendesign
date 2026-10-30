from __future__ import annotations

import asyncio
import posixpath
from collections.abc import Awaitable, Callable
from types import TracebackType
from typing import Any

from deepagents.backends.protocol import GrepResult, SandboxBackendProtocol
from app.workspace_runtime.workspace_draft import DraftReference

WorkspaceSessionFactory = Callable[[], Awaitable[Any]]


class WorkspaceRunScope:
    """Create one Workspace execution session on the first workspace tool call."""

    def __init__(
        self,
        session_factory: WorkspaceSessionFactory,
        *,
        timing: Any | None = None,
        draft_reference: DraftReference | None = None,
        draft_finalizer: Callable[[DraftReference], Awaitable[None]] | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._session: Any | None = None
        self._lock = asyncio.Lock()
        self.backend = LazyWorkspaceBackend(self)
        self.effective_run_context: Any | None = None
        self.timing = timing
        self.draft_reference = draft_reference
        self._draft_finalizer = draft_finalizer
        self.attachment_inputs = None
        self.file_capture_locks: dict[str, asyncio.Lock] = {}

    @property
    def started(self) -> bool:
        return self._session is not None

    async def ensure_workspace(self) -> Any:
        if self._session is not None:
            return self._session
        async with self._lock:
            if self._session is None:
                session = await self._session_factory()
                await session.__aenter__()
                self._session = session
                context = self.effective_run_context
                task = getattr(session, "task", None)
                if context is not None and task is not None:
                    self.effective_run_context = context.model_copy(
                        update={
                            "workspace_task_id": task.task_id,
                            "workspace_overlay_version": task.overlay_version,
                            "workspace_snapshot_id": task.base_snapshot_id,
                            "workspace_run_lease_id": session.lease.lease_id,
                            "sandbox_generation": session.managed.record.generation,
                        }
                    )
        return self._session

    async def finish_if_started(self, *, has_mutations: bool) -> None:
        if self._session is None:
            return
        await self._session.finish(has_mutations=has_mutations, keep_alive=True)
        self.draft_reference = None

    async def seal_pending_draft(self, interrupt_id: str) -> DraftReference | None:
        if self._session is None:
            return self.draft_reference
        reference = await self._session.seal_pending_draft(interrupt_id)
        self.draft_reference = reference
        return reference

    async def finalize_pending_draft(self) -> None:
        reference = self.draft_reference
        if reference is None or self._session is not None:
            return
        if self._draft_finalizer is None:
            raise RuntimeError("workspace draft finalizer is unavailable")
        await self._draft_finalizer(reference)
        self.draft_reference = None

    async def __aenter__(self) -> WorkspaceRunScope:
        return self

    async def __aexit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool:
        if self._session is None:
            return False
        return bool(
            await self._session.__aexit__(exception_type, exception, traceback)
        )


class LazyWorkspaceBackend(SandboxBackendProtocol):
    """Deep Agents backend that delegates to its official E2B backend lazily."""

    def __init__(self, execution: WorkspaceRunScope) -> None:
        self._execution = execution

    @property
    def id(self) -> str:
        # Never expose the provider instance identifier through backend metadata.
        return "workspace-task"

    async def _delegate(self) -> Any:
        session = await self._execution.ensure_workspace()
        return session.managed.backend

    async def als(self, path: str) -> Any:
        return await (await self._delegate()).als(path)

    async def aread(self, file_path: str, offset: int = 0, limit: int = 2000) -> Any:
        return await (await self._delegate()).aread(file_path, offset, limit)

    async def awrite(self, file_path: str, content: str) -> Any:
        from app.agent.params.middleware.file_change import capture_mutation

        session = await self._execution.ensure_workspace()
        lock = self._execution.file_capture_locks.setdefault(
            posixpath.normpath(file_path), asyncio.Lock()
        )
        async with lock:
            return await capture_mutation(
                session=session,
                path=file_path,
                operation="write",
                invoke=lambda: session.managed.backend.awrite(file_path, content),
                expected_input={"content": content},
            )

    async def aedit(
        self,
        file_path: str,
        old_string: str,
        new_string: str,
        replace_all: bool = False,
    ) -> Any:
        from app.agent.params.middleware.file_change import capture_mutation

        session = await self._execution.ensure_workspace()
        lock = self._execution.file_capture_locks.setdefault(
            posixpath.normpath(file_path), asyncio.Lock()
        )
        async with lock:
            return await capture_mutation(
                session=session,
                path=file_path,
                operation="edit",
                invoke=lambda: session.managed.backend.aedit(
                    file_path, old_string, new_string, replace_all
                ),
                expected_input={
                    "old_string": old_string,
                    "new_string": new_string,
                    "replace_all": replace_all,
                },
            )

    async def aglob(self, pattern: str, path: str | None = None) -> Any:
        return await (await self._delegate()).aglob(pattern, path)

    async def agrep(
        self,
        pattern: str,
        path: str | None = None,
        glob: str | None = None,
        *,
        max_count: int | None = None,
    ) -> GrepResult:
        # langchain-e2b still exposes the older three-argument grep contract.
        result = await (await self._delegate()).agrep(pattern, path, glob)
        if max_count is None or result.matches is None or len(result.matches) <= max_count:
            return result
        return GrepResult(
            error=result.error,
            matches=result.matches[:max_count],
            truncated=True,
        )

    async def aexecute(self, command: str, *, timeout: int | None = None) -> Any:
        session = await self._execution.ensure_workspace()
        if self._execution.attachment_inputs is not None:
            await self._execution.attachment_inputs.prepare(session)
        return await session.managed.backend.aexecute(command, timeout=timeout)

    async def aupload_files(self, files: list[tuple[str, bytes]]) -> Any:
        return await (await self._delegate()).aupload_files(files)

    async def adownload_files(self, paths: list[str]) -> Any:
        return await (await self._delegate()).adownload_files(paths)
