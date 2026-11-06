from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from io import BytesIO
from pathlib import Path, PurePosixPath
from threading import Event
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError

from src.infrastructure.app_factory import uvicorn_selector_event_loop_factory
from src.infrastructure.database.session import create_session_factory
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.retrieval.profile import RepresentationProfile
from tests.integration.knowledge.test_knowledge_catalog_api import _config, _settings

PROFILE = RepresentationProfile(version="test-v1", chunking_version="test-v1")


@pytest.fixture
def setup_catalog(postgres_url: str, tmp_path: Path):
    command.upgrade(_config(postgres_url), "head")
    engine = create_engine(postgres_url)
    base_id, document_id = uuid4(), uuid4()
    with engine.begin() as c:
        c.execute(text("INSERT INTO knowledge_bases(id,name) VALUES (:id,'test')"), {"id": base_id})
        c.execute(
            text(
                "INSERT INTO knowledge_documents(id,knowledge_base_id,source_kind,source_identity_sha256,display_name) VALUES (:id,:base,'local_file',:sha,'test.pdf')"
            ),
            {"id": document_id, "base": base_id, "sha": "a" * 64},
        )
    yield engine, create_session_factory(_settings(postgres_url, tmp_path)), base_id, document_id
    engine.dispose()


def test_reparse_creates_new_identity(setup_catalog):
    from src.modules.knowledge.models import CanonicalBlock, CanonicalRevision, SourceRevision

    engine, _, base, document = setup_catalog
    source, first, second, block = (uuid4() for _ in range(4))
    from sqlalchemy.orm import Session

    with Session(engine) as s, s.begin():
        s.add(
            SourceRevision(
                id=source,
                knowledge_base_id=base,
                document_id=document,
                sha256="a" * 64,
                size_bytes=4,
                artifact_ref="source/original.pdf",
            )
        )
        s.flush()
        for rev, parser in ((first, "parser-1"), (second, "parser-2")):
            s.add(
                CanonicalRevision(
                    id=rev,
                    source_revision_id=source,
                    parser_version=parser,
                    normalizer_version="v1",
                    manifest_sha256="b" * 64,
                )
            )
        s.flush()
        for rev, digest in ((first, "c" * 64), (second, "d" * 64)):
            s.add(
                CanonicalBlock(
                    canonical_revision_id=rev,
                    block_id=block,
                    source_location_json={"kind": "unknown"},
                    content_sha256=digest,
                    artifact_ref="derived/blocks.jsonl",
                )
            )
    with Session(engine) as s:
        rows = (
            s.execute(select(CanonicalBlock).order_by(CanonicalBlock.content_sha256))
            .scalars()
            .all()
        )
        assert [(r.canonical_revision_id, r.content_sha256) for r in rows] == [
            (first, "c" * 64),
            (second, "d" * 64),
        ]
    with pytest.raises(DBAPIError), engine.begin() as c:
        c.execute(
            text(
                "UPDATE knowledge_canonical_blocks SET content_sha256=:sha WHERE canonical_revision_id=:id"
            ),
            {"sha": "e" * 64, "id": first},
        )


def test_publication_cas_rejects_stale_writer(setup_catalog, tmp_path: Path):
    from sqlalchemy.orm import Session

    from src.modules.knowledge.artifacts.manifest import GenerationManifest
    from src.modules.knowledge.models import IndexGeneration
    from src.modules.knowledge.publication import CatalogConflict, PublicationService

    engine, factory, _, _ = setup_catalog
    ids = [uuid4(), uuid4()]
    manifests = [
        GenerationManifest(
            generation_id=i,
            profile=PROFILE,
            high_water_mark=0,
            canonical_revisions=(),
            coverage="complete",
            asset_refs=(),
        )
        for i in ids
    ]
    with Session(engine) as s, s.begin():
        for manifest in manifests:
            s.add(
                IndexGeneration(
                    id=manifest.generation_id,
                    manifest_json=manifest.model_dump(mode="json"),
                    manifest_sha256=manifest.sha256,
                    state="ready",
                )
            )
    service = PublicationService(
        factory, ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    )

    async def race():
        return await asyncio.gather(
            *(service.publish_generation(m, expected_catalog_revision=0) for m in manifests),
            return_exceptions=True,
        )

    with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
        results = runner.run(race())
    assert sum(isinstance(r, CatalogConflict) for r in results) == 1
    assert sum(not isinstance(r, Exception) for r in results) == 1
    with engine.begin() as c:
        c.execute(text("UPDATE knowledge_generation_catalog SET high_water_mark=1 WHERE id=1"))
    with (
        asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner,
        pytest.raises(CatalogConflict),
    ):
        runner.run(service.publish_generation(manifests[0], expected_catalog_revision=1))


def test_rollback_keeps_assets(setup_catalog, tmp_path: Path):
    from sqlalchemy.orm import Session

    from src.modules.knowledge.artifacts.manifest import (
        GenerationArtifact,
        GenerationManifest,
        GenerationSource,
    )
    from src.modules.knowledge.models import (
        CanonicalBlock,
        CanonicalRevision,
        GenerationCanonicalRevision,
        IndexGeneration,
        KnowledgeGenerationCatalog,
        SourceRevision,
    )
    from src.modules.knowledge.publication import GenerationNotReady, PublicationService

    engine, factory, base, document = setup_catalog
    first, second, third = uuid4(), uuid4(), uuid4()
    source, canonical = uuid4(), uuid4()
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(base, document, canonical)
    record = store.write_immutable(
        ids, PurePosixPath("derived/old.png"), BytesIO(b"old canonical asset")
    )
    old_asset = store.version_root(ids) / "derived" / "old.png"
    asset = GenerationArtifact(
        knowledge_base_id=base,
        document_id=document,
        version_id=canonical,
        relative_path=str(record.relative_path),
        sha256=record.sha256,
        size_bytes=record.size_bytes,
    )
    original = store.write_immutable(ids, PurePosixPath("source/original.pdf"), BytesIO(b"source"))
    canonical_manifest = store.write_immutable(
        ids, PurePosixPath("manifests/canonical.json"), BytesIO(b"canonical manifest")
    )
    artifacts = (
        asset,
        *(
            GenerationArtifact(
                knowledge_base_id=base,
                document_id=document,
                version_id=canonical,
                relative_path=str(item.relative_path),
                sha256=item.sha256,
                size_bytes=item.size_bytes,
            )
            for item in (original, canonical_manifest)
        ),
    )
    mapping = GenerationSource(source_revision_id=source, canonical_revision_id=canonical)
    good = GenerationManifest(
        generation_id=first,
        profile=PROFILE,
        high_water_mark=0,
        canonical_revisions=(mapping,),
        coverage="partial",
        coverage_gaps=("missing page",),
        asset_refs=artifacts,
    )
    next_generation = GenerationManifest(
        generation_id=second,
        profile=PROFILE,
        high_water_mark=0,
        canonical_revisions=(mapping,),
        coverage="partial",
        coverage_gaps=("missing page",),
        asset_refs=artifacts,
    )
    incomplete = next_generation.model_copy(update={"generation_id": third})
    with Session(engine) as s, s.begin():
        s.add(
            SourceRevision(
                id=source,
                knowledge_base_id=base,
                document_id=document,
                sha256=original.sha256,
                size_bytes=original.size_bytes,
                artifact_ref="source/original.pdf",
            )
        )
        s.flush()
        s.add(
            CanonicalRevision(
                id=canonical,
                source_revision_id=source,
                parser_version="v1",
                normalizer_version="v1",
                manifest_sha256=canonical_manifest.sha256,
            )
        )
        s.flush()
        s.add(
            CanonicalBlock(
                canonical_revision_id=canonical,
                block_id=uuid4(),
                source_location_json={"kind": "unknown"},
                content_sha256=record.sha256,
                artifact_ref=str(record.relative_path),
            )
        )
        s.add_all(
            [
                IndexGeneration(
                    id=first,
                    manifest_json=good.model_dump(mode="json"),
                    manifest_sha256=good.sha256,
                    state="building",
                ),
                IndexGeneration(
                    id=second,
                    manifest_json=next_generation.model_dump(mode="json"),
                    manifest_sha256=next_generation.sha256,
                    state="building",
                ),
                IndexGeneration(
                    id=third,
                    manifest_json=incomplete.model_dump(mode="json"),
                    manifest_sha256=incomplete.sha256,
                    state="building",
                ),
            ]
        )
        s.flush()
        s.add_all(
            [
                GenerationCanonicalRevision(
                    generation_id=generation,
                    canonical_revision_id=canonical,
                    source_revision_id=source,
                )
                for generation in (first, second, third)
            ]
        )
        s.flush()
        with pytest.raises(DBAPIError), s.begin_nested():
            s.execute(
                text(
                    "INSERT INTO knowledge_canonical_blocks(canonical_revision_id,block_id,source_location_json,content_sha256,artifact_ref) VALUES (:id,:block,'{\"kind\":\"unknown\"}',:sha,'derived/late.jsonl')"
                ),
                {"id": canonical, "block": uuid4(), "sha": "c" * 64},
            )
        s.get(IndexGeneration, first).state = "ready"
        s.get(IndexGeneration, second).state = "ready"
    service = PublicationService(factory, store)
    with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
        runner.run(service.publish_generation(good, expected_catalog_revision=0))
        with pytest.raises(GenerationNotReady):
            runner.run(service.publish_generation(incomplete, expected_catalog_revision=1))
        runner.run(service.publish_generation(next_generation, expected_catalog_revision=1))
        assert old_asset.read_bytes() == b"old canonical asset"
        runner.run(service.publish_generation(good, expected_catalog_revision=2))
    with Session(engine) as s:
        assert s.get(KnowledgeGenerationCatalog, 1).current_generation_id == first
        assert (
            s.get(IndexGeneration, first).manifest_json["asset_refs"][0]["relative_path"]
            == "derived/old.png"
        )
        assert s.get(IndexGeneration, second).state == "superseded"
        assert old_asset.read_bytes() == b"old canonical asset"
    with pytest.raises(DBAPIError), engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO knowledge_canonical_blocks(canonical_revision_id,block_id,source_location_json,content_sha256,artifact_ref) VALUES (:id,:block,'{\"kind\":\"unknown\"}',:sha,'derived/late.jsonl')"
            ),
            {"id": canonical, "block": uuid4(), "sha": "c" * 64},
        )


def test_sealing_serializes_late_block_insert(setup_catalog):
    from sqlalchemy.orm import Session

    from src.modules.knowledge.artifacts.manifest import GenerationManifest
    from src.modules.knowledge.models import CanonicalRevision, IndexGeneration, SourceRevision

    engine, _, base, document = setup_catalog
    source, canonical, generation, block = (uuid4() for _ in range(4))
    manifest = GenerationManifest(
        generation_id=generation,
        profile=PROFILE,
        high_water_mark=0,
        canonical_revisions=(),
        coverage="complete",
        asset_refs=(),
    )
    with Session(engine) as s, s.begin():
        s.add(
            SourceRevision(
                id=source,
                knowledge_base_id=base,
                document_id=document,
                sha256="a" * 64,
                size_bytes=1,
                artifact_ref="source/original.pdf",
            )
        )
        s.flush()
        s.add(
            CanonicalRevision(
                id=canonical,
                source_revision_id=source,
                parser_version="v1",
                normalizer_version="v1",
                manifest_sha256="b" * 64,
            )
        )
        s.add(
            IndexGeneration(
                id=generation,
                manifest_json=manifest.model_dump(mode="json"),
                manifest_sha256=manifest.sha256,
                state="building",
            )
        )
    locked, release, started = Event(), Event(), Event()

    def seal():
        with engine.begin() as c:
            c.execute(
                text(
                    "INSERT INTO knowledge_generation_canonical_revisions(generation_id,canonical_revision_id,source_revision_id) VALUES (:generation,:canonical,:source)"
                ),
                {"generation": generation, "canonical": canonical, "source": source},
            )
            locked.set()
            assert release.wait(10)

    def insert_block():
        with engine.begin() as c:
            started.set()
            c.execute(
                text(
                    "INSERT INTO knowledge_canonical_blocks(canonical_revision_id,block_id,source_location_json,content_sha256,artifact_ref) VALUES (:id,:block,'{\"kind\":\"unknown\"}',:sha,'derived/late.jsonl')"
                ),
                {"id": canonical, "block": block, "sha": "c" * 64},
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        sealing = pool.submit(seal)
        assert locked.wait(10)
        inserting = pool.submit(insert_block)
        try:
            assert started.wait(10)
            with pytest.raises(TimeoutError):
                inserting.result(timeout=0.5)
        finally:
            release.set()
        sealing.result(timeout=10)
        with pytest.raises(DBAPIError):
            inserting.result(timeout=10)
    with engine.connect() as c:
        assert (
            c.scalar(
                text(
                    "SELECT count(*) FROM knowledge_canonical_blocks WHERE canonical_revision_id=:id"
                ),
                {"id": canonical},
            )
            == 0
        )


@pytest.mark.parametrize("fault", ["unlisted", "missing", "corrupt", "mismatch", "linked_base"])
def test_publication_rejects_unverified_block_body(setup_catalog, tmp_path: Path, fault):
    from sqlalchemy.orm import Session

    from src.modules.knowledge.artifacts.manifest import (
        GenerationArtifact,
        GenerationManifest,
        GenerationSource,
    )
    from src.modules.knowledge.models import (
        CanonicalBlock,
        CanonicalRevision,
        GenerationCanonicalRevision,
        IndexGeneration,
        KnowledgeGenerationCatalog,
        SourceRevision,
    )
    from src.modules.knowledge.publication import GenerationNotReady, PublicationService

    engine, factory, base, document = setup_catalog
    source, canonical, generation, previous = uuid4(), uuid4(), uuid4(), uuid4()
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids = ArtifactIds(base, document, canonical)
    original = store.write_immutable(ids, PurePosixPath("source/original"), BytesIO(b"source"))
    canon_manifest = store.write_immutable(
        ids, PurePosixPath("manifests/canonical.json"), BytesIO(b"manifest")
    )
    body = store.write_immutable(ids, PurePosixPath("derived/body"), BytesIO(b"body"))
    records = (
        (original, canon_manifest) if fault == "unlisted" else (original, canon_manifest, body)
    )
    assets = tuple(
        GenerationArtifact(
            knowledge_base_id=base,
            document_id=document,
            version_id=canonical,
            relative_path=str(r.relative_path),
            size_bytes=r.size_bytes,
            sha256=r.sha256,
        )
        for r in records
    )
    manifest = GenerationManifest(
        generation_id=generation,
        profile=PROFILE,
        high_water_mark=0,
        canonical_revisions=(
            GenerationSource(source_revision_id=source, canonical_revision_id=canonical),
        ),
        coverage="complete",
        asset_refs=assets,
    )
    with Session(engine) as s, s.begin():
        s.add(
            SourceRevision(
                id=source,
                knowledge_base_id=base,
                document_id=document,
                sha256=original.sha256,
                size_bytes=original.size_bytes,
                artifact_ref=str(original.relative_path),
            )
        )
        s.flush()
        s.add(
            CanonicalRevision(
                id=canonical,
                source_revision_id=source,
                parser_version="v1",
                normalizer_version="v1",
                manifest_sha256=canon_manifest.sha256,
            )
        )
        s.flush()
        s.add(
            CanonicalBlock(
                canonical_revision_id=canonical,
                block_id=uuid4(),
                source_location_json={"kind": "unknown"},
                artifact_ref=str(body.relative_path),
                content_sha256="f" * 64 if fault == "mismatch" else body.sha256,
            )
        )
        s.add(
            IndexGeneration(
                id=previous, manifest_json={}, manifest_sha256="a" * 64, state="published"
            )
        )
        s.flush()
        s.get(KnowledgeGenerationCatalog, 1).current_generation_id = previous
        s.add(
            IndexGeneration(
                id=generation,
                manifest_json=manifest.model_dump(mode="json"),
                manifest_sha256=manifest.sha256,
                state="building",
            )
        )
        s.flush()
        s.add(
            GenerationCanonicalRevision(
                generation_id=generation, canonical_revision_id=canonical, source_revision_id=source
            )
        )
        s.flush()
        s.get(IndexGeneration, generation).state = "ready"
    path = store.version_root(ids) / "derived" / "body"
    if fault in {"missing", "corrupt"}:
        path.chmod(0o666)
        if fault == "missing":
            path.unlink()
        else:
            path.write_bytes(b"bad!")
    if fault == "linked_base":
        import os
        import subprocess

        base_path = store.root / "artifacts" / str(base)
        external = tmp_path / "external"
        base_path.rename(external)
        sentinel = external / "sentinel"
        sentinel.write_bytes(b"untouched")
        if os.name == "nt":
            subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(base_path), str(external)],
                check=True,
                capture_output=True,
            )
        else:
            base_path.symlink_to(external, target_is_directory=True)
    with (
        asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner,
        pytest.raises(GenerationNotReady),
    ):
        runner.run(
            PublicationService(factory, store).publish_generation(
                manifest, expected_catalog_revision=0
            )
        )
    with Session(engine) as s:
        catalog = s.get(KnowledgeGenerationCatalog, 1)
        assert (catalog.revision, catalog.current_generation_id) == (0, previous)
        assert s.get(IndexGeneration, previous).state == "published"
        assert s.get(IndexGeneration, generation).state == "ready"
    if fault == "linked_base":
        assert sentinel.read_bytes() == b"untouched"
