from uuid import UUID, uuid4

import pytest

from src.modules.knowledge.generation import representation_partitions
from src.modules.knowledge.ingestion.checkpoints import (
    IngestionCheckpoint,
    IntakeCheckpoint,
    OperationCheckpoint,
    OperationCheckpointConflict,
    require_processable_operation,
)
from src.modules.knowledge.models import KnowledgeIngestionJob
from tests.support.representations import fixture_manifest


def expanded(manifest, sizes):
    unit = manifest.units[0]
    units = tuple(
        unit.model_copy(
            update={
                "representation_id": UUID(int=i + 1),
                "content_reference": unit.content_reference.model_copy(
                    update={"relative_path": f"representations/input-{i}", "size_bytes": size}
                ),
            }
        )
        for i, size in enumerate(sizes)
    )
    return manifest.model_copy(
        update={"units": units, "artifacts": tuple(u.content_reference for u in units)}
    )


def test_partition_is_stable_and_bounds_both_unit_count_and_input_bytes(tmp_path):
    _, manifest = fixture_manifest(tmp_path)
    large = expanded(manifest, [1] * 65)
    partitions = representation_partitions(large)
    assert [len(p.units) for p in partitions] == [64, 1]
    assert partitions == representation_partitions(
        large.model_copy(update={"units": tuple(reversed(large.units))})
    )
    assert [
        len(p.units) for p in representation_partitions(expanded(manifest, [4_000_000] * 3))
    ] == [2, 1]
    with pytest.raises(ValueError, match="budget"):
        representation_partitions(expanded(manifest, [8_000_001]))


def test_v2_preserves_measured_intake_without_content_or_legacy_vector_slots():
    intake = IntakeCheckpoint.model_validate(
        {
            "sha256": "a" * 64,
            "sizeBytes": 30,
            "mediaType": "image/png",
            "suffix": ".png",
            "sourceIdentitySha256": "b" * 64,
        }
    )
    checkpoint = IngestionCheckpoint(
        stage="accepted", intake=intake, candidate_canonical_id=uuid4()
    )
    assert checkpoint.model_copy(update={"stage": "staged"}).intake == intake
    assert (
        IngestionCheckpoint.model_validate(checkpoint.model_dump(mode="json", by_alias=True))
        == checkpoint
    )
    with pytest.raises(ValueError):
        IngestionCheckpoint(stage="accepted", vector_names=("text_sparse",))
    with pytest.raises(ValueError):
        IngestionCheckpoint(stage="accepted", schema_version=1)


def test_published_operation_is_terminal_for_generation_effects():
    job = KnowledgeIngestionJob(
        id=uuid4(), stage="published", source_revision_id=uuid4(), generation=uuid4()
    )
    loaded = OperationCheckpoint(job, IngestionCheckpoint(stage="published"), job.generation)
    with pytest.raises(OperationCheckpointConflict, match="not prepared"):
        require_processable_operation(loaded)


def test_failed_new_attempt_keeps_valid_member_index_eligible():
    import src.modules.knowledge.artifacts.manifest as types

    assert hasattr(types, "GenerationMemberVisibility")
    visibility = types.GenerationMemberVisibility(
        canonical_revision_id=uuid4(),
        knowledge_base_id=uuid4(),
        document_id=uuid4(),
        base_state="active",
        document_state="failed",
        enabled=True,
        document_revision=3,
    )
    assert visibility.index_eligible
    for state in ("active", "processing", "failed"):
        observed = visibility.model_copy(update={"document_state": state, "document_revision": 10})
        assert observed.visibility_key == visibility.visibility_key


def test_generation_manifest_requires_explicit_visibility_and_exact_indexed_subset():
    from src.modules.knowledge.artifacts.manifest import (
        GenerationManifest,
        GenerationMemberVisibility,
        GenerationSource,
    )
    from src.modules.knowledge.retrieval.profile import RepresentationProfile

    canonical, source = uuid4(), uuid4()
    member = GenerationMemberVisibility(
        canonical_revision_id=canonical,
        knowledge_base_id=uuid4(),
        document_id=uuid4(),
        base_state="active",
        document_state="active",
        enabled=True,
        document_revision=1,
    )
    values = {
        "generation_id": uuid4(),
        "profile": RepresentationProfile(version="test", chunking_version="test"),
        "high_water_mark": 0,
        "canonical_revisions": (
            GenerationSource(source_revision_id=source, canonical_revision_id=canonical),
        ),
        "coverage": "complete",
        "asset_refs": (),
    }
    with pytest.raises(ValueError):
        GenerationManifest(**values)
    with pytest.raises(ValueError):
        GenerationManifest(**values, member_visibility=(member,), indexed_canonical_revision_ids=())
    manifest = GenerationManifest(
        **values, member_visibility=(member,), indexed_canonical_revision_ids=(canonical,)
    )
    assert manifest.indexed_canonical_revision_ids == (canonical,)
