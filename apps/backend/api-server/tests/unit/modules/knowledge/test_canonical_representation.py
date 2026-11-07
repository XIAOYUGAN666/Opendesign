from __future__ import annotations

import hashlib
import os
import subprocess
from io import BytesIO
from pathlib import PurePosixPath
from uuid import uuid4

import pytest

from src.modules.knowledge.artifacts.manifest import SourceInventory, SourceObject
from src.modules.knowledge.artifacts.store import (
    ArtifactIds,
    ArtifactStore,
    ArtifactStoreError,
    _filesystem_path,
)
from src.modules.knowledge.ingestion.stages.normalize import (
    MinerUNormalizer,
    NormalizedBlock,
    SegmentRepresentation,
)
from src.modules.knowledge.representation.canonical import (
    CanonicalReader,
    CanonicalWriter,
    canonical_from_content,
    canonical_from_normalized,
)
from src.modules.knowledge.representation.types import (
    CanonicalBody,
    IndexCoverage,
    PageAsset,
    PageTransform,
    RepresentationManifest,
    RepresentationUnit,
)
from src.modules.knowledge.retrieval.contracts import PageLocation
from src.modules.knowledge.retrieval.profile import RepresentationProfile
from src.modules.knowledge.schemas import KnowledgeCodeContent, KnowledgeTableContent


def body():
    block = NormalizedBlock(
        block_id=uuid4(),
        source_format="content_list_v2",
        source_pointer="item/0",
        type="table",
        page_index=0,
        reading_order=0,
        text="<table>original</table>",
        captions=("caption",),
        footnotes=("units and conditions",),
        raw_block={"type": "table", "secret": "original provider object"},
        raw_block_sha256="a" * 64,
    )
    return canonical_from_normalized(block, location=PageLocation(kind="page", physical_page=1))


def test_body_is_bounded_frozen_private_and_exact_bytes():
    item = body()
    data = item.to_bytes()
    assert data.endswith(b"\n")
    assert CanonicalBody.model_validate_json(data) == item
    assert "original" not in repr(item)
    item.block.raw_block["secret"] = "changed"
    assert item.to_bytes() == data
    assert item.sha256 == hashlib.sha256(data).hexdigest()
    with pytest.raises(ValueError):
        item.model_copy(update={"revision": 0}).to_bytes()


def test_edit_preserves_original_provenance_and_location():
    prior = body()
    mutation = uuid4()
    edited = canonical_from_content(
        block_id=prior.block.block_id,
        content=KnowledgeTableContent(html="<table>edited</table>", caption="new"),
        prior=prior,
        enabled=False,
        deleted=False,
        revision=2,
        mutation_id=mutation,
        prior_canonical_revision_id=uuid4(),
    )
    assert edited.block.text == "<table>edited</table>"
    assert edited.block.raw_block == prior.block.raw_block
    assert edited.block.raw_block_sha256 == prior.block.raw_block_sha256
    assert edited.block.footnotes == ()
    assert edited.location == prior.location
    assert edited.mutation_id == mutation and edited.origin == "edited"
    assert prior.block.text == "<table>original</table>"


def test_edit_code_language_is_current_semantics_not_provider_raw():
    prior = canonical_from_normalized(
        body().block.model_copy(update={"type": "code"}),
        location=PageLocation(kind="page", physical_page=1),
    )
    edited = canonical_from_content(
        block_id=prior.block.block_id,
        content=KnowledgeCodeContent(text="return 1", language="python"),
        prior=prior,
        enabled=True,
        deleted=False,
        revision=2,
        mutation_id=uuid4(),
        prior_canonical_revision_id=uuid4(),
    )
    assert edited.block.language == "python"
    assert edited.block.raw_block == prior.block.raw_block


def test_materialization_and_reader_closure(tmp_path):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(uuid4(), uuid4(), uuid4())
    source = store.write_immutable(ids, PurePosixPath("source/original.pdf"), BytesIO(b"source"))
    writer = CanonicalWriter(None, store)
    item = body()
    params = {
        "operation_id": uuid4(),
        "canonical_revision_id": ids.version_id,
        "source_revision_id": uuid4(),
        "source_reference": store.reference(ids, source),
        "parser_version": "p1",
        "normalizer_version": "n1",
        "inventory": SourceInventory(objects=(), status="unknown", gaps=("unsupported_inventory",)),
        "blocks": (item,),
        "assets": (),
    }
    manifest = writer.materialize(**params)
    assert writer.materialize(**params) == manifest
    assert manifest.source.sha256 == source.sha256
    record = manifest.blocks[0]
    assert record.body.sha256 == hashlib.sha256(item.to_bytes()).hexdigest()
    assert record.body.relative_path == f"canonical/blocks/{item.block.block_id}.json"
    assert CanonicalReader(None, store).read_body(record) == item
    with pytest.raises(ArtifactStoreError):
        writer.materialize(**(params | {"blocks": (item.model_copy(update={"enabled": False}),)}))
    path = _filesystem_path(store.version_root(ids) / record.body.relative_path)
    path.chmod(0o666)
    path.write_bytes(b"corrupt")
    with pytest.raises(ArtifactStoreError):
        CanonicalReader(None, store).read_body(record)


def test_profile_digest_covers_all_reproduction_settings():
    profile = RepresentationProfile(version="v1", chunking_version="c1")
    assert profile.sha256 == hashlib.sha256(profile.to_bytes()).hexdigest()
    for field, value in (
        ("normalizer_version", "n2"),
        ("chunk_budget", 2048),
        ("text_preprocessing_version", "p2"),
        ("page_render_version", "r2"),
    ):
        assert profile.model_copy(update={field: value}).sha256 != profile.sha256


def test_manifest_rejects_duplicate_cross_scope_and_unlisted_bodies(tmp_path):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(uuid4(), uuid4(), uuid4())
    source = store.write_immutable(ids, PurePosixPath("source/original.pdf"), BytesIO(b"source"))
    manifest = CanonicalWriter(None, store).materialize(
        operation_id=uuid4(),
        canonical_revision_id=ids.version_id,
        source_revision_id=uuid4(),
        source_reference=store.reference(ids, source),
        parser_version="p1",
        normalizer_version="n1",
        inventory=SourceInventory(objects=(), status="unknown", gaps=("unknown",)),
        blocks=(body(),),
        assets=(),
    )
    for update in (
        {"blocks": manifest.blocks * 2},
        {"artifacts": (manifest.source,)},
        {"canonical_revision_id": uuid4()},
        {"parent_canonical_revision_id": manifest.canonical_revision_id},
    ):
        with pytest.raises(ValueError):
            type(manifest).model_validate(manifest.model_dump() | update)


def test_normalizer_captures_semantic_fields_once_without_changing_raw():
    raw = {
        "type": "code",
        "page_idx": 0,
        "content": {"code_content": "return 1", "code_language": "python"},
    }
    segment = SegmentRepresentation(
        segment_id="one",
        source_format="content_list_v2",
        source_file="content.json",
        blocks=[raw],
        page_map={0: 0},
        core_original_pages=frozenset({0}),
    )
    normalized = MinerUNormalizer(uuid4(), {}).normalize((segment,)).blocks[0]
    assert normalized.language == "python"
    assert normalized.raw_block == raw
    formula = raw | {
        "type": "equation_interline",
        "content": {"math_content": "x=1", "math_type": "latex"},
    }
    normalized_formula = (
        MinerUNormalizer(uuid4(), {})
        .normalize((segment.model_copy(update={"blocks": [formula]}),))
        .blocks[0]
    )
    assert normalized_formula.math_type == "latex"
    paragraph = raw | {"type": "paragraph", "content": {"paragraph_content": [{"text": "A"}]}}
    normalized_text = (
        MinerUNormalizer(uuid4(), {})
        .normalize((segment.model_copy(update={"blocks": [paragraph]}),))
        .blocks[0]
    )
    assert normalized_text.structure[0]["content"] == paragraph["content"]


def test_inventory_and_body_budgets_are_enforced_on_validation():
    with pytest.raises(ValueError):
        SourceInventory(objects=(), status="verified", gaps=())
    location = PageLocation(kind="page", physical_page=1)
    with pytest.raises(ValueError):
        SourceInventory(
            objects=(SourceObject(object_key="page:1", location=location),) * 2,
            status="verified",
            gaps=(),
        )
    with pytest.raises(ValueError, match="byte budget"):
        CanonicalBody.model_validate(
            body().model_dump() | {"block": body().block.model_dump() | {"text": "x" * 8_000_001}}
        )


def test_deep_canonical_paths_refuse_ancestor_junction(tmp_path):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(uuid4(), uuid4(), uuid4())
    relative = PurePosixPath(f"canonical/blocks/{uuid4()}.json")
    record = store.write_immutable(ids, relative, BytesIO(b"canonical body"))
    with store.open_verified(store.reference(ids, record)) as stream:
        assert stream.read() == b"canonical body"
    base_path = store.root / "artifacts" / str(ids.knowledge_base_id)
    external = tmp_path / "external"
    base_path.rename(external)
    sentinel = external / "sentinel"
    sentinel.write_bytes(b"preserved")
    if os.name == "nt":
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(base_path), str(external)],
            check=True,
            capture_output=True,
        )
    else:
        base_path.symlink_to(external, target_is_directory=True)
    with pytest.raises(ArtifactStoreError):
        store.open_verified(store.reference(ids, record))
    with pytest.raises(ArtifactStoreError):
        store.write_immutable(ids, relative, BytesIO(b"canonical body"))
    assert sentinel.read_bytes() == b"preserved"


@pytest.mark.skipif(os.name != "nt", reason="Windows extended path junction boundary")
def test_junction_beyond_260_characters_is_observed_before_resolution(tmp_path):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(uuid4(), uuid4(), uuid4())
    relative = PurePosixPath("canonical") / ("long" * 20)
    junction = store.version_root(ids).joinpath(*relative.parts)
    _filesystem_path(junction.parent).mkdir(parents=True, exist_ok=True)
    external = tmp_path / "external"
    external.mkdir()
    assert len(str(junction)) > 260
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(_filesystem_path(junction)), str(external)],
        check=True,
        capture_output=True,
    )
    with pytest.raises(ArtifactStoreError):
        store.write_immutable(ids, relative / "body.json", BytesIO(b"body"))
    assert not (external / "body.json").exists()


def test_edit_requires_actual_prior_owning_revision():
    prior = body()
    with pytest.raises(ValueError, match="prior owning revision"):
        canonical_from_content(
            block_id=prior.block.block_id,
            content=KnowledgeTableContent(html="updated"),
            prior=prior,
            enabled=True,
            deleted=False,
            revision=2,
            mutation_id=uuid4(),
        )


def test_snapshot_mutation_is_explicit_and_preserves_mixed_body_provenance(tmp_path):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(uuid4(), uuid4(), uuid4())
    source = store.write_immutable(ids, PurePosixPath("source/original.pdf"), BytesIO(b"source"))
    inherited = body()
    inherited = inherited.model_copy(
        update={
            "origin": "edited",
            "mutation_id": uuid4(),
            "prior_canonical_revision_id": uuid4(),
            "prior_block_id": inherited.block.block_id,
        }
    )
    edited = body()
    edited = edited.model_copy(
        update={
            "origin": "edited",
            "mutation_id": uuid4(),
            "prior_canonical_revision_id": uuid4(),
            "prior_block_id": edited.block.block_id,
        }
    )
    current_mutation = uuid4()
    manifest = CanonicalWriter(None, store).materialize(
        operation_id=uuid4(),
        canonical_revision_id=ids.version_id,
        source_revision_id=uuid4(),
        source_reference=store.reference(ids, source),
        parser_version="p1",
        normalizer_version="n1",
        inventory=SourceInventory(objects=(), status="unknown", gaps=("unknown",)),
        blocks=(inherited, edited),
        assets=(),
        current_mutation_id=current_mutation,
    )
    assert manifest.mutation_id == current_mutation
    assert tuple(
        CanonicalReader(None, store).read_body(r).mutation_id for r in manifest.blocks
    ) == (inherited.mutation_id, edited.mutation_id)


def test_visual_body_references_and_parent_cycles_are_verified(tmp_path):
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(uuid4(), uuid4(), uuid4())
    source = store.write_immutable(ids, PurePosixPath("source/original.pdf"), BytesIO(b"source"))
    from src.modules.knowledge.ingestion.stages.normalize import AssetReference

    item = body()
    params = {
        "operation_id": uuid4(),
        "canonical_revision_id": ids.version_id,
        "source_revision_id": uuid4(),
        "source_reference": store.reference(ids, source),
        "parser_version": "p1",
        "normalizer_version": "n1",
        "inventory": SourceInventory(objects=(), status="unknown", gaps=("unknown",)),
        "assets": (),
    }
    unlisted = item.model_copy(
        update={
            "block": item.block.model_copy(
                update={
                    "asset_refs": (
                        AssetReference(
                            relative_path="mineru/image.png", size_bytes=2, sha256="a" * 64
                        ),
                    )
                }
            )
        }
    )
    with pytest.raises(ValueError, match="visual asset"):
        CanonicalWriter(None, store).materialize(**params, blocks=(unlisted,))
    ids2 = ArtifactIds(ids.knowledge_base_id, ids.document_id, uuid4())
    other = body()
    first = item.model_copy(
        update={"block": item.block.model_copy(update={"parent_block_id": other.block.block_id})}
    )
    second = other.model_copy(
        update={"block": other.block.model_copy(update={"parent_block_id": item.block.block_id})}
    )
    with pytest.raises(ValueError, match="cycle"):
        CanonicalWriter(None, store).materialize(
            **(params | {"canonical_revision_id": ids2.version_id}), blocks=(first, second)
        )


def test_consumer_contracts_freeze_scoped_content_and_precise_coverage():
    from src.modules.knowledge.artifacts.manifest import GenerationArtifact

    canonical, first, second = uuid4(), uuid4(), uuid4()
    artifact = GenerationArtifact(
        knowledge_base_id=uuid4(),
        document_id=uuid4(),
        version_id=canonical,
        relative_path="derived/unit.txt",
        sha256="a" * 64,
        size_bytes=4,
    )
    unit = RepresentationUnit(
        representation_id=first,
        entity_id=uuid4(),
        entity_kind="block",
        representation_kind="text",
        canonical_block_ids=(uuid4(),),
        parent_entity_id=None,
        location=PageLocation(kind="page", physical_page=1),
        content_reference=artifact,
        input_sha256="b" * 64,
        searchable_text="text",
        exact_fields={"standard_raw": ("GB 1",)},
    )
    manifest = RepresentationManifest(
        canonical_revision_id=canonical,
        source_revision_id=uuid4(),
        profile=RepresentationProfile(version="v1", chunking_version="c1"),
        units=(unit,),
        artifacts=(artifact,),
        coverage="complete",
        coverage_gaps=(),
    )
    unit.exact_fields["standard_raw"] = ("changed",)
    assert manifest.units[0].exact_fields["standard_raw"] == ("GB 1",)
    assert "GB 1" not in repr(manifest)
    import json

    assert "searchable_text" not in json.loads(manifest.to_bytes())["units"][0]
    assert manifest.units[0].searchable_text == "text"
    with pytest.raises(ValueError):
        manifest.model_copy(update={"canonical_revision_id": uuid4()})
    IndexCoverage(
        generation_id=uuid4(),
        canonical_revision_id=canonical,
        expected_representation_ids=(first, second),
        indexed_representation_ids=(first,),
        failures={str(second): "embedding_failed"},
    )
    with pytest.raises(ValueError):
        IndexCoverage(
            generation_id=uuid4(),
            canonical_revision_id=canonical,
            expected_representation_ids=(first,),
            indexed_representation_ids=(second,),
            failures={},
        )
    transform = PageTransform(
        physical_page=1,
        crop_box_points=(0, 0, 100, 100),
        rotation_degrees=0,
        pixel_size=(200, 200),
        page_points_to_pixels=(2, 0, 0, 2, 0, 0),
    )
    with pytest.raises(ValueError):
        PageAsset(
            reference=artifact,
            location=PageLocation(kind="page", physical_page=2),
            transform=transform,
            masked_block_ids=(),
        )
