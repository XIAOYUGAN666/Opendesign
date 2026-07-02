from __future__ import annotations

from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend, StoreBackend

from app.agent.params.memory import MEMORIES_MOUNT, MEMORY_STORE_NAMESPACE
from app.agent.params.skills.paths import SKILLS_DIR, SKILLS_MOUNT


def create_backend_param() -> CompositeBackend:
    return CompositeBackend(
        default=StateBackend(),
        routes={
            SKILLS_MOUNT: FilesystemBackend(root_dir=SKILLS_DIR, virtual_mode=True),
            MEMORIES_MOUNT: StoreBackend(namespace=lambda _runtime: MEMORY_STORE_NAMESPACE),
        },
    )
