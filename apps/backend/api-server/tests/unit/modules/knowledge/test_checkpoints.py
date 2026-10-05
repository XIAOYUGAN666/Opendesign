from __future__ import annotations

from uuid import UUID

import pytest

from src.modules.knowledge.enums import IngestionStage
from src.modules.knowledge.ingestion.checkpoints import (
    CheckpointArtifact,
    IngestionCheckpoint,
    assert_transition,
    retry_delay_seconds,
)


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (IngestionStage.ACCEPTED, IngestionStage.STAGED),
        (IngestionStage.STAGED, IngestionStage.SOURCE_PREPARED),
        (IngestionStage.AWAITING_CONFIRMATION, IngestionStage.SOURCE_PREPARED),
        (IngestionStage.SOURCE_PREPARED, IngestionStage.MINERU_SUBMITTED),
        (IngestionStage.MINERU_SUBMITTED, IngestionStage.MINERU_PROCESSING),
        (IngestionStage.MINERU_PROCESSING, IngestionStage.ARTIFACTS_SAVED),
        (IngestionStage.ARTIFACTS_SAVED, IngestionStage.NORMALIZED),
        (IngestionStage.NORMALIZED, IngestionStage.CHUNKED),
        (IngestionStage.CHUNKED, IngestionStage.EMBEDDED),
        (IngestionStage.EMBEDDED, IngestionStage.QDRANT_STAGED),
        (IngestionStage.QDRANT_STAGED, IngestionStage.COVERAGE_VERIFIED),
        (IngestionStage.COVERAGE_VERIFIED, IngestionStage.PUBLISHED),
    ],
)
def test_legal_forward_transitions(current: IngestionStage, target: IngestionStage) -> None:
    assert_transition(current, target)


def test_terminal_and_skipped_transitions_are_rejected() -> None:
    for current, target in (
        (IngestionStage.PUBLISHED, IngestionStage.CHUNKED),
        (IngestionStage.ARTIFACTS_SAVED, IngestionStage.EMBEDDED),
        (IngestionStage.TERMINAL_FAILED, IngestionStage.SOURCE_PREPARED),
    ):
        with pytest.raises(ValueError, match="illegal ingestion transition"):
            assert_transition(current, target)


def test_checkpoint_requires_unique_hash_verified_artifacts_and_nonnegative_counts() -> None:
    artifact = CheckpointArtifact(
        relative_path="derived/chunks.jsonl",
        size_bytes=2,
        sha256="a" * 64,
    )
    checkpoint = IngestionCheckpoint(
        stage=IngestionStage.CHUNKED,
        artifacts=(artifact,),
        counts={"blockCount": 1, "chunkCount": 1},
        vector_names=("text_dense", "text_sparse"),
        point_ids=(UUID(int=1),),
    )
    assert IngestionCheckpoint.model_validate_json(checkpoint.model_dump_json()) == checkpoint

    with pytest.raises(ValueError):
        IngestionCheckpoint(
            stage=IngestionStage.CHUNKED,
            artifacts=(artifact, artifact),
        )
    with pytest.raises(ValueError):
        IngestionCheckpoint(stage=IngestionStage.CHUNKED, counts={"chunkCount": -1})


def test_retry_backoff_is_capped_and_jitter_is_bounded() -> None:
    assert retry_delay_seconds(1, jitter=0.0) == 1.0
    assert retry_delay_seconds(5, jitter=0.0) == 16.0
    assert retry_delay_seconds(99, jitter=0.0) == 300.0
    assert 8.0 <= retry_delay_seconds(4, jitter=1.0) <= 10.0
