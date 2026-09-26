from __future__ import annotations

from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from deepagents.backends.protocol import SandboxBackendProtocol
from e2b import AsyncSandbox

from app.agent.params.memory import MEMORIES_DIR, MEMORIES_MOUNT
from app.agent.params.skills.paths import SKILLS_DIR, SKILLS_MOUNT
from app.project_runtime.sandbox.e2b import create_execution_backend


_LOCAL_ROUTES = {
    SKILLS_MOUNT: FilesystemBackend(root_dir=SKILLS_DIR, virtual_mode=True),
    MEMORIES_MOUNT: FilesystemBackend(root_dir=MEMORIES_DIR, virtual_mode=True),
    "/large_tool_results/": StateBackend(),
    "/conversation_history/": StateBackend(),
}


def is_local_backend_path(path: str) -> bool:
    """Match the same mount roots that CompositeBackend routes locally."""
    return any(
        path == prefix.rstrip("/") or path.startswith(prefix)
        for prefix in _LOCAL_ROUTES
    )


def create_backend_param(
    *,
    sandbox: AsyncSandbox | None = None,
    backend: SandboxBackendProtocol | None = None,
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
        routes=dict(_LOCAL_ROUTES),
    )
