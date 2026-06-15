from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class RequestContext:
    """Authenticated tenant context shared by APIs, modules, and agent runs."""

    user_id: str
    organization_id: str
    workspace_id: str
    permissions: frozenset[str] = field(default_factory=frozenset)

    def agent_server_metadata(self, *, project_id: str | None = None) -> dict[str, str]:
        metadata = {
            "owner_id": self.user_id,
            "organization_id": self.organization_id,
            "workspace_id": self.workspace_id,
        }
        if project_id:
            metadata["project_id"] = project_id
        return metadata
