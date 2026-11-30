from __future__ import annotations

from deepagents import FilesystemPermission

from src.agent.graphs.memory import MEMORIES_MOUNT
from src.agent.graphs.skills.paths import SKILLS_MOUNT


def create_permissions_param(*, attachments: bool = False) -> list[FilesystemPermission]:
    return [
        FilesystemPermission(
            operations=["write"],
            paths=[f"{SKILLS_MOUNT}**", f"{MEMORIES_MOUNT}**", *(["/attachments/**"] if attachments else [])],
            mode="deny",
        )
    ]
