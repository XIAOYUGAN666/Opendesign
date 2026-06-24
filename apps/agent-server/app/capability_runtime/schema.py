from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

CapabilityDomain = Literal[
    "web",
    "knowledge",
    "engineering_software",
    "workspace",
    "frontend",
    "system",
    "compute",
    "communication",
    "database",
]
ExecutionLocation = Literal["server", "mcp", "client"]


class Capability(BaseModel):
    capabilityId: str
    providerId: str
    domain: CapabilityDomain
    resourceType: str
    actions: list[str] = Field(min_length=1)
    risks: list[str] = Field(min_length=1)
    execution: ExecutionLocation
    displayName: str | None = None
    description: str | None = None
    sourceManifestId: str | None = None
    sourceManifestVersion: str | None = None
    profiles: dict[str, object] = Field(default_factory=dict)


class CapabilityRegistry(BaseModel):
    version: int = 1
    capabilities: list[Capability]

    def by_id(self, capability_id: str) -> Capability:
        for capability in self.capabilities:
            if capability.capabilityId == capability_id:
                return capability
        raise KeyError(capability_id)
