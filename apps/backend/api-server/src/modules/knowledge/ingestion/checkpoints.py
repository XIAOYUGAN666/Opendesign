from __future__ import annotations

from typing import Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.modules.knowledge.artifacts.path_policy import validate_relative_path
from src.modules.knowledge.enums import IngestionStage

_VECTOR_NAMES = frozenset({"text_dense", "text_sparse", "multimodal_dense"})
_COUNT_NAMES = frozenset(
    {"segmentCount", "artifactCount", "blockCount", "chunkCount", "pointCount"}
)
_TERMINAL = frozenset(
    {
        IngestionStage.PUBLISHED,
        IngestionStage.DUPLICATE,
        IngestionStage.ACTION_REQUIRED,
        IngestionStage.TERMINAL_FAILED,
    }
)
_FORWARD: dict[IngestionStage, frozenset[IngestionStage]] = {
    IngestionStage.ACCEPTED: frozenset({IngestionStage.STAGED}),
    IngestionStage.STAGED: frozenset(
        {IngestionStage.AWAITING_CONFIRMATION, IngestionStage.SOURCE_PREPARED}
    ),
    IngestionStage.AWAITING_CONFIRMATION: frozenset({IngestionStage.SOURCE_PREPARED}),
    IngestionStage.SOURCE_PREPARED: frozenset({IngestionStage.MINERU_SUBMITTED}),
    IngestionStage.MINERU_SUBMITTED: frozenset(
        {IngestionStage.MINERU_PROCESSING, IngestionStage.ARTIFACTS_SAVED}
    ),
    IngestionStage.MINERU_PROCESSING: frozenset({IngestionStage.ARTIFACTS_SAVED}),
    IngestionStage.ARTIFACTS_SAVED: frozenset({IngestionStage.NORMALIZED}),
    IngestionStage.NORMALIZED: frozenset({IngestionStage.CHUNKED}),
    IngestionStage.CHUNKED: frozenset({IngestionStage.EMBEDDED}),
    IngestionStage.EMBEDDED: frozenset({IngestionStage.QDRANT_STAGED}),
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


class IngestionCheckpoint(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: int = 1
    stage: IngestionStage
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
