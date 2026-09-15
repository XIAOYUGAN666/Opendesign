from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from langchain_core.messages import ToolMessage
from pydantic import BaseModel, ConfigDict, Field

from app.agent.params.subagents.knowledge_researcher.schemas import SafeEvidence, SnapshotId


class KnowledgeToolArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    snapshot_id: SnapshotId
    evidence: tuple[SafeEvidence, ...]
    limitations: tuple[str, ...] = ()
    physical_attempts: int = Field(default=1, ge=1, le=2)


@dataclass(frozen=True)
class EvidenceRegistry:
    snapshot_id: str | None
    evidence: dict[str, SafeEvidence]

    def id_for_key(self, key: str) -> str | None:
        for evidence_id, item in self.evidence.items():
            if item.evidence_key == key:
                return evidence_id
        return None


def build_registry(messages: Iterable[object]) -> EvidenceRegistry:
    snapshot_id: str | None = None
    ordered: dict[str, SafeEvidence] = {}
    for message in messages:
        if not isinstance(message, ToolMessage) or message.name != "search_knowledge":
            continue
        try:
            artifact = KnowledgeToolArtifact.model_validate(message.artifact)
        except Exception:
            raise ValueError("invalid knowledge tool artifact") from None
        if snapshot_id is not None and artifact.snapshot_id != snapshot_id:
            raise ValueError("mixed knowledge snapshots")
        snapshot_id = artifact.snapshot_id
        for item in artifact.evidence:
            if any(existing.evidence_key == item.evidence_key and existing != item for existing in ordered.values()):
                raise ValueError("conflicting knowledge evidence")
            if any(existing.evidence_key == item.evidence_key for existing in ordered.values()):
                continue
            ordered[f"E{len(ordered) + 1}"] = item
    return EvidenceRegistry(snapshot_id=snapshot_id, evidence=ordered)
