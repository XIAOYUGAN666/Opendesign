from __future__ import annotations

from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from e2b import AsyncSandbox

from app.agent.params.memory import MEMORIES_DIR, MEMORIES_MOUNT
from app.agent.params.skills.paths import SKILLS_DIR, SKILLS_MOUNT
from app.project_runtime.sandbox.e2b import create_execution_backend


_LOCAL_ROUTES = {
    SKILLS_MOUNT: FilesystemBackend(root_dir=SKILLS_DIR, virtual_mode=True),
    MEMORIES_MOUNT: FilesystemBackend(root_dir=MEMORIES_DIR, virtual_mode=True),
}


def create_backend_param(*, sandbox: AsyncSandbox | None = None) -> CompositeBackend:
    default = StateBackend() if sandbox is None else create_execution_backend(sandbox)
    return CompositeBackend(
        default=default,
        routes=dict(_LOCAL_ROUTES),
    )
