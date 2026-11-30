from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.knowledge.artifacts.manifest import (
    GenerationArtifact,
    GenerationMemberVisibility,
    PrivateArtifactModel,
    validate_generation_members,
)
from src.modules.knowledge.artifacts.path_policy import validate_relative_path
from src.modules.knowledge.enums import IngestionStage
from src.modules.knowledge.ingestion.stages.embed import EmbeddingCacheRecord
from src.modules.knowledge.models import KnowledgeIngestionJob, KnowledgeMutation
from src.modules.knowledge.representation.types import IndexCoverage
from src.modules.knowledge.retrieval.profile import RepresentationProfile
from src.modules.knowledge.schemas import PROCESSING_LOG_LIMIT, KnowledgeProcessingLog

_VECTOR_NAMES = frozenset({"text_dense", "visual_dense"})
_COUNT_NAMES = frozenset(
    {"segmentCount", "artifactCount", "blockCount", "chunkCount", "pointCount"}
)
_TERMINAL = frozenset(
    {
        IngestionStage.PUBLISHED,
        IngestionStage.DUPLICATE,
        IngestionStage.ACTION_REQUIRED,
        IngestionStage.TERMINAL_FAILED,
        IngestionStage.CANCELED,
    }
)
_FORWARD: dict[IngestionStage, frozenset[IngestionStage]] = {
    IngestionStage.ACCEPTED: frozenset({IngestionStage.STAGED}),
    IngestionStage.STAGED: frozenset({IngestionStage.SOURCE_PREPARED}),
    IngestionStage.SOURCE_PREPARED: frozenset({IngestionStage.MINERU_SUBMITTED}),
    IngestionStage.MINERU_SUBMITTED: frozenset(
        {IngestionStage.MINERU_PROCESSING, IngestionStage.ARTIFACTS_SAVED}
    ),
    IngestionStage.MINERU_PROCESSING: frozenset({IngestionStage.ARTIFACTS_SAVED}),
    IngestionStage.ARTIFACTS_SAVED: frozenset({IngestionStage.NORMALIZED}),
    IngestionStage.NORMALIZED: frozenset({IngestionStage.CHUNKED}),
    IngestionStage.CHUNKED: frozenset({IngestionStage.QDRANT_STAGED}),
    IngestionStage.QDRANT_STAGED: frozenset({IngestionStage.COVERAGE_VERIFIED}),
    IngestionStage.COVERAGE_VERIFIED: frozenset({IngestionStage.PUBLISHED}),
}


class CheckpointArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    relative_path: str = Field(min_length=1)
    size_bytes: int = Field(ge=0)
    sha256: str = Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")

    @field_validator("relative_path")
    @classmethod
    def path_is_version_relative(cls, value: str) -> str:
        validate_relative_path(value)
        return value


class FrozenCanonical(PrivateArtifactModel):
    knowledge_base_id: UUID
    document_id: UUID
    source_revision_id: UUID
    canonical_revision_id: UUID
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class CacheAttempt(PrivateArtifactModel):
    batch_name: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    cache_record: EmbeddingCacheRecord | None = None


class PartitionCheckpoint(PrivateArtifactModel):
    canonical_revision_id: UUID
    ordinal: int = Field(ge=0)
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_representation_ids: tuple[UUID, ...] = Field(max_length=64)
    input_size_bytes: int = Field(ge=0, le=8_000_000)
    attempts: tuple[CacheAttempt, ...] = ()
    coverage: IndexCoverage | None = None


class GenerationReservation(PrivateArtifactModel):
    generation_id: UUID
    index_layout: Literal["document-revisions-v1"] | None = None
    inherited_canonical_ids: frozenset[UUID] = frozenset()
    attempt_token: UUID
    operation_kind: Literal["content", "visibility", "catalog_remove"] = "content"
    changed_document_id: UUID | None
    candidate_canonical_id: UUID | None
    profile: RepresentationProfile
    expected_catalog_revision: int = Field(ge=0)
    high_water_mark: int = Field(ge=0)
    canonical_map: tuple[FrozenCanonical, ...] = Field(max_length=100_000)
    member_visibility: tuple[GenerationMemberVisibility, ...]
    indexed_canonical_revision_ids: tuple[UUID, ...]
    partitions: tuple[PartitionCheckpoint, ...] = ()
    index_prepared: bool = False
    representations_prepared: bool = False
    representation_manifests: tuple[GenerationArtifact, ...] = ()
    ready_manifest_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @field_serializer("inherited_canonical_ids", when_used="json")
    def serialize_inherited_canonical_ids(self, ids: frozenset[UUID]) -> list[str]:
        return sorted(map(str, ids))

    @property
    def can_stage_independently(self) -> bool:
        return (
            self.index_layout is not None
            and self.operation_kind == "content"
            and set(self.indexed_canonical_revision_ids) - self.inherited_canonical_ids
            <= {self.candidate_canonical_id}
        )

    @model_validator(mode="after")
    def unique_mapping(self) -> Self:
        if self.operation_kind == "content" and (
            self.changed_document_id is None or self.candidate_canonical_id is None
        ):
            raise ValueError("content generation requires candidate ownership")
        if self.operation_kind != "content" and (
            self.changed_document_id is not None or self.candidate_canonical_id is not None
        ):
            raise ValueError("membership generation cannot reserve a content candidate")
        validate_generation_members(
            tuple(x.canonical_revision_id for x in self.canonical_map),
            self.member_visibility,
            self.indexed_canonical_revision_ids,
        )
        if len({r.version_id for r in self.representation_manifests}) != len(
            self.representation_manifests
        ) or any(
            r.version_id not in self.indexed_canonical_revision_ids
            or r.relative_path != f"representations/{self.profile.sha256}/manifest.json"
            for r in self.representation_manifests
        ):
            raise ValueError("representation receipt scope mismatch")
        if not self.inherited_canonical_ids <= {
            e.canonical_revision_id for e in self.canonical_map
        }:
            raise ValueError("inherited member escaped generation")
        if (
            self.representations_prepared
            and {r.version_id for r in self.representation_manifests}
            != set(self.indexed_canonical_revision_ids) - self.inherited_canonical_ids
        ):
            raise ValueError("representation receipts must cover indexed members exactly")
        for entry in self.canonical_map:
            if not any(
                (m.canonical_revision_id, m.document_id, m.knowledge_base_id)
                == (entry.canonical_revision_id, entry.document_id, entry.knowledge_base_id)
                for m in self.member_visibility
            ):
                raise ValueError("generation visibility ownership mismatch")
        if len({x.document_id for x in self.canonical_map}) != len(self.canonical_map):
            raise ValueError("generation requires one canonical per document")
        if len({x.source_revision_id for x in self.canonical_map}) != len(self.canonical_map):
            raise ValueError("generation requires one canonical per source")
        keys = [(p.canonical_revision_id, p.ordinal) for p in self.partitions]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate generation partition")
        for partition in self.partitions:
            if (
                partition.canonical_revision_id
                not in {x for x in self.indexed_canonical_revision_ids}
                - self.inherited_canonical_ids
            ):
                raise ValueError("partition escaped generation")
            for attempt in partition.attempts:
                record = attempt.cache_record
                if record is not None and record.batch_name != attempt.batch_name:
                    raise ValueError("cache record name mismatch")
        return self


class PublicationReceipt(PrivateArtifactModel):
    generation_id: UUID
    catalog_revision: int = Field(ge=1)
    manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    intent: Literal["publish", "rollback"] = "publish"


class IntakeCheckpoint(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, hide_input_in_errors=True, validate_by_name=True
    )
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(alias="sizeBytes", gt=0)
    media_type: str = Field(alias="mediaType", min_length=1, max_length=255)
    suffix: str = Field(pattern=r"^\.[a-zA-Z0-9]{1,16}$")
    source_identity_sha256: str = Field(alias="sourceIdentitySha256", pattern=r"^[0-9a-f]{64}$")
    reuse_canonical_id: UUID | None = Field(
        default=None, alias="reuseCanonicalId", exclude_if=lambda value: value is None
    )


class IngestionCheckpoint(PrivateArtifactModel):
    schema_version: Literal[2] = 2
    processing_logs: tuple[KnowledgeProcessingLog, ...] = Field(
        default=(), max_length=PROCESSING_LOG_LIMIT
    )
    stage: IngestionStage
    artifact_manifest_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    segment_count: int | None = Field(default=None, ge=0)
    source_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    source_size_bytes: int | None = Field(default=None, gt=0)
    source_revision_id: UUID | None = None
    candidate_canonical_id: UUID | None = None
    candidate_history: tuple[UUID, ...] = ()
    intake: IntakeCheckpoint | None = None
    command_reference: GenerationArtifact | None = None
    generation_reservation: GenerationReservation | None = None
    generation_history: tuple[GenerationReservation, ...] = ()
    publication_receipt: PublicationReceipt | None = None
    artifacts: tuple[CheckpointArtifact, ...] = ()
    counts: dict[str, int] = Field(default_factory=dict)
    vector_names: tuple[str, ...] = ()
    point_ids: tuple[UUID, ...] = ()
    embedding_cache_sha256: str | None = Field(
        default=None, min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$"
    )

    @model_validator(mode="after")
    def values_are_canonical_and_unique(self) -> Self:
        paths = tuple(artifact.relative_path for artifact in self.artifacts)
        if len(paths) != len(set(paths)):
            raise ValueError("checkpoint artifact paths must be unique")
        if not set(self.counts) <= _COUNT_NAMES or any(
            isinstance(value, bool) or value < 0 for value in self.counts.values()
        ):
            raise ValueError("checkpoint counts are invalid")
        if (
            len(self.vector_names) != len(set(self.vector_names))
            or not set(self.vector_names) <= _VECTOR_NAMES
            or len(self.point_ids) != len(set(self.point_ids))
        ):
            raise ValueError("checkpoint vector identity is invalid")
        return self


class OperationCheckpointConflict(RuntimeError):
    """The durable operation cannot own the proposed external work."""


@dataclass(frozen=True)
class OperationCheckpoint:
    operation: KnowledgeIngestionJob | KnowledgeMutation
    checkpoint: IngestionCheckpoint
    attempt_token: UUID


async def load_operation_checkpoint(
    session: AsyncSession, operation_id: UUID, *, for_update: bool = False
) -> OperationCheckpoint:
    """Adapter for the two existing journals; preserves C1 intake/command metadata."""
    job = await session.get(
        KnowledgeIngestionJob,
        operation_id,
        with_for_update=for_update,
        populate_existing=for_update,
    )
    if job is not None:
        raw = job.checkpoint_json
        payload = {k: v for k, v in raw.items() if k in IngestionCheckpoint.model_fields}
        payload.setdefault("stage", job.stage)
        payload.setdefault("source_revision_id", job.source_revision_id)
        payload.setdefault("candidate_canonical_id", job.candidate_canonical_id)
        for name, original in (
            ("artifact_manifest_sha256", "artifactManifestSha256"),
            ("segment_count", "segmentCount"),
            ("source_sha256", "sourceSha256"),
            ("source_size_bytes", "sourceSizeBytes"),
        ):
            if original in raw and name not in payload:
                payload[name] = raw[original]
        checkpoint = IngestionCheckpoint.model_validate(payload)
        return OperationCheckpoint(job, checkpoint, job.generation)
    operation = await session.get(
        KnowledgeMutation, operation_id, with_for_update=for_update, populate_existing=for_update
    )
    if operation is None:
        raise OperationCheckpointConflict("operation reservation unavailable")
    metadata = operation.command_json.get("scope") in {
        "generation_rollback",
        "document_patch",
        "document_batch",
        "catalog_remove",
    }
    if operation.candidate_canonical_id is None and not metadata:
        raise OperationCheckpointConflict("operation reservation unavailable")
    raw = (operation.result_json or {}).get("checkpoint", {})
    payload = dict(raw)
    payload.setdefault(
        "stage", IngestionStage.COVERAGE_VERIFIED if metadata else IngestionStage.NORMALIZED
    )
    payload.setdefault("candidate_canonical_id", operation.candidate_canonical_id)
    if "command_reference" in operation.command_json:
        payload.setdefault("command_reference", operation.command_json["command_reference"])
    checkpoint = IngestionCheckpoint.model_validate(payload)
    return OperationCheckpoint(
        operation, checkpoint, operation.candidate_canonical_id or operation.id
    )


def write_operation_checkpoint(
    operation: KnowledgeIngestionJob | KnowledgeMutation, checkpoint: IngestionCheckpoint
) -> None:
    value = checkpoint.model_dump(mode="json", by_alias=True)
    if isinstance(operation, KnowledgeIngestionJob):
        operation.checkpoint_json = {**operation.checkpoint_json, **value}
    else:
        operation.result_json = {**(operation.result_json or {}), "checkpoint": value}


def require_processable_operation(loaded: OperationCheckpoint) -> None:
    operation = loaded.operation
    if isinstance(operation, KnowledgeIngestionJob):
        if (
            operation.stage
            in {
                "accepted",
                "staged",
                "cancel_requested",
                "canceled",
                "published",
                "terminal_failed",
                "duplicate",
                "action_required",
                "retryable_failed",
            }
            or operation.cancel_requested_at is not None
        ):
            raise OperationCheckpointConflict("ingestion is not prepared for processing")
        if operation.source_revision_id is None:
            raise OperationCheckpointConflict("source reservation unavailable")
    else:
        metadata = operation.command_json.get("scope") in {
            "document_patch",
            "document_batch",
            "catalog_remove",
        }
        if operation.state not in {"queued", "running"} or (
            not metadata and operation.command_json.get("ready") is not True
        ):
            raise OperationCheckpointConflict("mutation command is not ready")


async def relevant_generation_reservations(
    session: AsyncSession, base_id: UUID, *, document_id: UUID | None = None
) -> tuple[tuple[UUID, GenerationReservation], ...]:
    """Deletion enumerates *all* owners, including an operation in another base.

    Include terminal/history reservations: unrowed external collections and orphan
    cache roots still belong to the original operation until verified cleanup.
    Caller establishes its deletion admission/HWM boundary before enumeration.
    """
    result: list[tuple[UUID, GenerationReservation]] = []
    member = {"knowledge_base_id": str(base_id)}
    if document_id is not None:
        member["document_id"] = str(document_id)
    scope = {"canonical_map": [member]}
    current = {"generation_reservation": scope}
    history = {"generation_history": [scope]}
    ingestion = KnowledgeIngestionJob.checkpoint_json
    mutation = KnowledgeMutation.result_json
    operations: list[KnowledgeIngestionJob | KnowledgeMutation] = list(
        (
            await session.scalars(
                select(KnowledgeIngestionJob).where(
                    or_(ingestion.contains(current), ingestion.contains(history))
                )
            )
        ).all()
    )
    operations.extend(
        (
            await session.scalars(
                select(KnowledgeMutation).where(
                    or_(
                        mutation.contains({"checkpoint": current}),
                        mutation.contains({"checkpoint": history}),
                    )
                )
            )
        ).all()
    )
    for operation in operations:
        raw: dict[str, Any] = (
            operation.checkpoint_json
            if isinstance(operation, KnowledgeIngestionJob)
            else (operation.result_json or {}).get("checkpoint", {})
        )
        if raw.get("schema_version") != 2:
            continue
        loaded = await load_operation_checkpoint(session, operation.id)
        checkpoint = loaded.checkpoint
        for reservation in (
            *checkpoint.generation_history,
            *((checkpoint.generation_reservation,) if checkpoint.generation_reservation else ()),
        ):
            if any(
                x.knowledge_base_id == base_id
                and (document_id is None or x.document_id == document_id)
                for x in reservation.canonical_map
            ):
                result.append((operation.id, reservation))
    return tuple(result)


def assert_transition(current: IngestionStage, target: IngestionStage) -> None:
    if current == target:
        return
    if current in _TERMINAL or target not in _FORWARD.get(current, frozenset()):
        raise ValueError(f"illegal ingestion transition: {current.value} -> {target.value}")


def retry_delay_seconds(
    attempt: int,
    *,
    jitter: float,
    base_seconds: float = 1.0,
    cap_seconds: float = 300.0,
) -> float:
    if attempt < 1 or not 0.0 <= jitter <= 1.0 or base_seconds <= 0 or cap_seconds <= 0:
        raise ValueError("retry policy is invalid")
    exponential = base_seconds * float(2 ** min(attempt - 1, 30))
    delay = min(cap_seconds, exponential)
    return float(min(cap_seconds, delay * (1.0 + 0.25 * jitter)))
