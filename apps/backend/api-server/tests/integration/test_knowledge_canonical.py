from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError
from pathlib import Path
from threading import Event
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError

from src.infrastructure.database.session import create_session_factory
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


def test_sealing_serializes_late_block_insert(setup_catalog):
    from sqlalchemy.orm import Session

    from src.modules.knowledge.artifacts.manifest import (
        GenerationManifest,
        GenerationMemberVisibility,
        GenerationSource,
    )
    from src.modules.knowledge.models import CanonicalRevision, IndexGeneration, SourceRevision

    engine, _, base, document = setup_catalog
    source, canonical, generation, block = (uuid4() for _ in range(4))
    manifest = GenerationManifest(
        generation_id=generation,
        profile=PROFILE,
        high_water_mark=0,
        canonical_revisions=(
            GenerationSource(source_revision_id=source, canonical_revision_id=canonical),
        ),
        member_visibility=(
            GenerationMemberVisibility(
                canonical_revision_id=canonical,
                knowledge_base_id=base,
                document_id=document,
                base_state="active",
                document_state="active",
                enabled=True,
                document_revision=1,
            ),
        ),
        indexed_canonical_revision_ids=(canonical,),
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
                    "INSERT INTO knowledge_generation_canonical_revisions(generation_id,canonical_revision_id,source_revision_id,document_id) VALUES (:generation,:canonical,:source,:document)"
                ),
                {
                    "generation": generation,
                    "canonical": canonical,
                    "source": source,
                    "document": document,
                },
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
