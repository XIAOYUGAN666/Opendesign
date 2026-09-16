from __future__ import annotations

import asyncio
import base64
import hashlib
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore, ArtifactStoreError
from src.modules.knowledge.integrations.qdrant import KnowledgeCandidate
from src.modules.knowledge.retrieval.contracts import SafeEvidence, VisualPart
from src.modules.knowledge.retrieval.profile import KnowledgeRetrievalProfileV1
from src.modules.knowledge.retrieval.snapshot import KnowledgeSnapshot, SnapshotDocumentVersion


class ProjectedKnowledgeEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    safe: SafeEvidence
    visual: VisualPart | None = Field(default=None, repr=False)


def _evidence_key(candidate: KnowledgeCandidate) -> str:
    source = "\0".join(
        (
            str(candidate.knowledge_base_id),
            str(candidate.document_id),
            str(candidate.version_id),
            str(candidate.point_id),
            hashlib.sha256((candidate.content or "").encode("utf-8")).hexdigest(),
            *candidate.asset_sha256,
        )
    )
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def project_candidates(
    snapshot: KnowledgeSnapshot,
    candidates: tuple[KnowledgeCandidate, ...],
    profile: KnowledgeRetrievalProfileV1,
) -> tuple[ProjectedKnowledgeEvidence, ...]:
    """Join indexed identities to frozen PostgreSQL display authority."""

    manifest: dict[tuple[UUID, UUID, UUID], SnapshotDocumentVersion] = {
        (item.knowledge_base_id, item.document_id, item.version_id): item
        for item in snapshot.documents
    }
    projected: list[ProjectedKnowledgeEvidence] = []
    seen: set[UUID] = set()
    for candidate in candidates:
        if candidate.point_id in seen:
            continue
        seen.add(candidate.point_id)
        item = manifest.get(
            (candidate.knowledge_base_id, candidate.document_id, candidate.version_id)
        )
        if item is None:
            raise ValueError("indexed candidate is outside the current-version manifest")
        projected.append(
            ProjectedKnowledgeEvidence(
                safe=SafeEvidence(
                    evidence_key=_evidence_key(candidate),
                    knowledge_base_id=item.knowledge_base_id,
                    knowledge_base_name=item.knowledge_base_name,
                    document_id=item.document_id,
                    document_name=item.document_name,
                    version_id=item.version_id,
                    point_id=candidate.point_id,
                    point_kind=candidate.point_kind.value,
                    page_index=candidate.page_index,
                    page_range=candidate.page_range,
                    excerpt=(candidate.content or "")[: profile.excerpt_max_chars],
                    has_visual=bool(candidate.asset_refs),
                    retrieval_branches=candidate.retrieval_branches,
                )
            )
        )
    return tuple(projected)


async def hydrate_visual_parts(
    snapshot: KnowledgeSnapshot,
    candidates: tuple[KnowledgeCandidate, ...],
    projected: tuple[ProjectedKnowledgeEvidence, ...],
    store: ArtifactStore,
    profile: KnowledgeRetrievalProfileV1,
) -> tuple[tuple[ProjectedKnowledgeEvidence, ...], tuple[str, ...]]:
    """Hydrate only top ranked, manifest-verified visuals into private parts."""

    by_point = {item.point_id: item for item in candidates}
    by_version = {
        (item.knowledge_base_id, item.document_id, item.version_id): item
        for item in snapshot.documents
    }
    remaining = profile.visual_total_bytes
    hydrated_count = 0
    result: list[ProjectedKnowledgeEvidence] = []
    limitations: list[str] = []
    for evidence in projected:
        safe = evidence.safe
        candidate = by_point.get(safe.point_id)
        if candidate is None or not candidate.asset_refs:
            result.append(evidence)
            continue
        if hydrated_count >= profile.visual_count_limit or remaining < 1:
            limitations.append("visual_budget_exceeded")
            result.append(evidence)
            continue
        manifest = by_version.get(
            (candidate.knowledge_base_id, candidate.document_id, candidate.version_id)
        )
        if manifest is None or len(candidate.asset_refs) != len(candidate.asset_sha256):
            limitations.append("invalid_visual_asset")
            result.append(evidence)
            continue
        try:
            verified = await asyncio.to_thread(
                store.read_visual_asset,
                ArtifactIds(
                    candidate.knowledge_base_id, candidate.document_id, candidate.version_id
                ),
                candidate.asset_refs[0],
                expected_manifest_sha256=manifest.artifact_manifest_sha256,
                expected_asset_sha256=candidate.asset_sha256[0],
                max_bytes=min(profile.visual_item_bytes, remaining),
            )
        except ArtifactStoreError:
            limitations.append("artifact_unavailable")
            result.append(evidence)
            continue
        remaining -= len(verified.data)
        hydrated_count += 1
        result.append(
            ProjectedKnowledgeEvidence(
                safe=safe.model_copy(update={"mime_type": verified.media_type}),
                visual=VisualPart(
                    evidence_key=safe.evidence_key,
                    mime_type=verified.media_type,
                    data_base64=base64.b64encode(verified.data).decode("ascii"),
                ),
            )
        )
    return tuple(result), tuple(dict.fromkeys(limitations))
