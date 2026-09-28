from __future__ import annotations

from pathlib import Path

from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from deepagents.backends.protocol import BackendProtocol, SandboxBackendProtocol
from e2b import AsyncSandbox

from app.agent.params.memory import MEMORIES_DIR, MEMORIES_MOUNT
from app.agent.params.skills.paths import SKILLS_MOUNT, managed_empty_skills_dir
from app.workspace_runtime.sandbox.e2b import create_execution_backend


_LOCAL_ROUTE_PREFIXES = (
    SKILLS_MOUNT, MEMORIES_MOUNT, "/large_tool_results/", "/conversation_history/", "/attachments/",
)


_EMPTY_SKILLS_BACKEND = FilesystemBackend(
    root_dir=managed_empty_skills_dir(), virtual_mode=True
)
_MEMORIES_BACKEND = FilesystemBackend(root_dir=MEMORIES_DIR, virtual_mode=True)


def _local_routes(skills_root: Path | None) -> dict:
    return {
        SKILLS_MOUNT: (
            FilesystemBackend(root_dir=skills_root, virtual_mode=True)
            if skills_root is not None
            else _EMPTY_SKILLS_BACKEND
        ),
        MEMORIES_MOUNT: _MEMORIES_BACKEND,
        "/large_tool_results/": StateBackend(),
        "/conversation_history/": StateBackend(),
    }


def is_local_backend_path(path: str) -> bool:
    """Match the same mount roots that CompositeBackend routes locally."""
    return any(
        path == prefix.rstrip("/") or path.startswith(prefix)
        for prefix in _LOCAL_ROUTE_PREFIXES
    )


def create_backend_param(
    *,
    sandbox: AsyncSandbox | None = None,
    backend: SandboxBackendProtocol | None = None,
    skills_root: Path | None = None,
    attachment_backend: BackendProtocol | None = None,
) -> CompositeBackend:
    if sandbox is not None and backend is not None:
        raise ValueError("provide either sandbox or backend")
    default = (
        backend
        if backend is not None
        else StateBackend()
        if sandbox is None
        else create_execution_backend(sandbox)
    )
    return CompositeBackend(
        default=default,
        routes={**_local_routes(skills_root), **({"/attachments/": attachment_backend} if attachment_backend is not None else {})},
    )
