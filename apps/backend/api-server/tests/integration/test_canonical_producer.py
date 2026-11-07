from __future__ import annotations

import asyncio
from io import BytesIO
from pathlib import PurePosixPath
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from src.modules.knowledge.artifacts.manifest import SourceInventory
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore, ArtifactStoreError
from src.modules.knowledge.enums import SourceKind
from src.modules.knowledge.models import (
    CanonicalBlock,
    CanonicalRevision,
    GenerationCanonicalRevision,
    IndexGeneration,
    SourceRevision,
)
from src.modules.knowledge.representation.canonical import (
    CanonicalReader,
    CanonicalWriter,
    canonical_from_content,
)
from src.modules.knowledge.schemas import KnowledgeTableContent
from tests.unit.modules.knowledge.test_canonical_representation import body

pytest_plugins = ("tests.support.canonical",)


def _prepared(factory, store, base, document):
    ids = ArtifactIds(base, document, uuid4())
    record = store.write_immutable(
        ids, PurePosixPath("source/original.pdf"), BytesIO(b"source bytes")
    )
    writer = CanonicalWriter(factory, store)
    params = {
        "operation_id": uuid4(),
        "canonical_revision_id": ids.version_id,
        "source_revision_id": uuid4(),
        "source_reference": store.reference(ids, record),
        "parser_version": "parser-1",
        "normalizer_version": "normalizer-1",
        "inventory": SourceInventory(objects=(), status="unknown", gaps=("synthetic_source",)),
        "blocks": (body(),),
        "assets": (),
    }
    return ids, record, writer, params


def _run(coro):
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        return runner.run(coro)


def test_source_canonical_atomic_retry_reparse_and_sealing(setup_catalog, tmp_path):
    engine, factory, base, document = setup_catalog
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids, record, writer, params = _prepared(factory, store, base, document)

    async def exercise():
        async with factory() as session, session.begin():
            source = await writer.register_source(
                session,
                source_revision_id=params["source_revision_id"],
                ids=ids,
                source=record,
                media_type="application/pdf",
                source_kind=SourceKind.LOCAL_FILE,
            )
            assert source.source_kind == "local_file"
        manifest = writer.materialize(**params)
        with Session(engine) as sync:
            assert sync.scalar(select(func.count()).select_from(CanonicalRevision)) == 0
        with pytest.raises(RuntimeError, match="checkpoint failed"):
            async with factory() as session, session.begin():
                await writer.persist(session, manifest=manifest)
                raise RuntimeError("checkpoint failed")
        with Session(engine) as sync:
            assert sync.scalar(select(func.count()).select_from(CanonicalRevision)) == 0
            assert sync.scalar(select(func.count()).select_from(CanonicalBlock)) == 0
        async with factory() as session, session.begin():
            canonical = await writer.persist(session, manifest=manifest)
            assert canonical.revision_number == 1 and canonical.document_id == document
        assert await CanonicalReader(factory, store).load_manifest(canonical) == manifest
        async with factory() as session, session.begin():
            again = await writer.persist(session, manifest=manifest)
            assert again.id == canonical.id and again.revision_number == 1
            reused = await writer.register_source(
                session,
                source_revision_id=uuid4(),
                ids=ids,
                source=record,
                media_type="application/pdf",
                source_kind=SourceKind.LOCAL_FILE,
            )
            assert reused.id == source.id
        next_id = uuid4()
        second = await writer.write(
            **(
                params
                | {
                    "canonical_revision_id": next_id,
                    "parser_version": "parser-2",
                    "parent_canonical_revision_id": canonical.id,
                }
            )
        )
        assert second.id != canonical.id and second.source_revision_id == source.id
        assert second.revision_number == 2 and second.parent_canonical_revision_id == canonical.id
        second_manifest = await CanonicalReader(factory, store).load_manifest(second)
        assert second_manifest.source.version_id == next_id
        assert second_manifest.source.sha256 == source.sha256
        mutation = uuid4()
        prior = params["blocks"][0]
        edited = canonical_from_content(
            block_id=prior.block.block_id,
            content=KnowledgeTableContent(html="<table>changed</table>"),
            prior=prior,
            enabled=True,
            deleted=False,
            revision=2,
            mutation_id=mutation,
            prior_canonical_revision_id=canonical.id,
        )
        edit_id = uuid4()
        edit_manifest = writer.materialize(
            **(
                params
                | {
                    "canonical_revision_id": edit_id,
                    "blocks": (edited,),
                    "parent_canonical_revision_id": second.id,
                    "current_mutation_id": mutation,
                }
            )
        )
        async with factory() as session, session.begin():
            edited_canonical = await writer.persist(session, manifest=edit_manifest)
            assert edited_canonical.mutation_id == mutation
        await CanonicalReader(factory, store).load_manifest(edited_canonical)
        foreign_provenance = edited.model_copy(update={"prior_canonical_revision_id": uuid4()})
        bad_manifest = writer.materialize(
            **(
                params
                | {
                    "canonical_revision_id": uuid4(),
                    "blocks": (foreign_provenance,),
                    "parent_canonical_revision_id": second.id,
                    "current_mutation_id": mutation,
                }
            )
        )
        with pytest.raises(ValueError, match="prior body ownership"):
            async with factory() as session, session.begin():
                await writer.persist(session, manifest=bad_manifest)
        generation = uuid4()
        async with factory() as session, session.begin():
            session.add(
                IndexGeneration(
                    id=generation, state="building", manifest_json={}, manifest_sha256="a" * 64
                )
            )
            await session.flush()
            session.add(
                GenerationCanonicalRevision(
                    generation_id=generation,
                    canonical_revision_id=canonical.id,
                    source_revision_id=source.id,
                )
            )
        async with factory() as session, session.begin():
            assert (await writer.persist(session, manifest=manifest)).id == canonical.id
        with pytest.raises(DBAPIError):
            async with factory() as session, session.begin():
                session.add(
                    CanonicalBlock(
                        canonical_revision_id=canonical.id,
                        block_id=uuid4(),
                        artifact_ref="canonical/blocks/late.json",
                        content_sha256="b" * 64,
                        source_location_json={"kind": "unknown"},
                    )
                )
        with Session(engine) as sync:
            saved = sync.scalar(
                select(CanonicalBlock).where(CanonicalBlock.canonical_revision_id == canonical.id)
            )
            assert saved.content_sha256 == manifest.blocks[0].body.sha256
            assert saved.content_sha256 != params["blocks"][0].block.raw_block_sha256

    _run(exercise())


def test_crash_before_manifest_has_no_canonical_row_and_retry_recovers(
    setup_catalog, tmp_path, monkeypatch
):
    engine, factory, base, document = setup_catalog
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids, record, writer, params = _prepared(factory, store, base, document)
    original_write = store.write_immutable

    def crash(ids, path, data):
        if str(path) == "manifests/canonical.json":
            raise RuntimeError("simulated process crash")
        return original_write(ids, path, data)

    async def exercise():
        async with factory() as session, session.begin():
            await writer.register_source(
                session,
                source_revision_id=params["source_revision_id"],
                ids=ids,
                source=record,
                media_type="application/pdf",
                source_kind=SourceKind.LOCAL_FILE,
            )
        monkeypatch.setattr(store, "write_immutable", crash)
        with pytest.raises(RuntimeError, match="simulated process crash"):
            await writer.write(**params)
        with Session(engine) as sync:
            assert sync.scalar(select(func.count()).select_from(CanonicalRevision)) == 0
        monkeypatch.setattr(store, "write_immutable", original_write)
        canonical = await writer.write(**params)
        assert len((await CanonicalReader(factory, store).load_manifest(canonical)).blocks) == 1

    _run(exercise())


def test_reader_and_retry_reject_extra_metadata(setup_catalog, tmp_path):
    engine, factory, base, document = setup_catalog
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids, record, writer, params = _prepared(factory, store, base, document)

    async def exercise():
        async with factory() as session, session.begin():
            await writer.register_source(
                session,
                source_revision_id=params["source_revision_id"],
                ids=ids,
                source=record,
                media_type="application/pdf",
                source_kind=SourceKind.LOCAL_FILE,
            )
        canonical = await writer.write(**params)
        manifest = await CanonicalReader(factory, store).load_manifest(canonical)
        with Session(engine) as sync, sync.begin():
            sync.add(
                CanonicalBlock(
                    canonical_revision_id=canonical.id,
                    block_id=uuid4(),
                    artifact_ref="canonical/blocks/extra.json",
                    content_sha256="c" * 64,
                    source_location_json={"kind": "unknown"},
                )
            )
        with pytest.raises(ValueError, match="projection mismatch"):
            await CanonicalReader(factory, store).load_manifest(canonical)
        with pytest.raises(ValueError, match="projection mismatch"):
            async with factory() as session, session.begin():
                await writer.persist(session, manifest=manifest)

    _run(exercise())


def test_source_registration_requires_measured_actual_bytes(setup_catalog, tmp_path):
    _, factory, base, document = setup_catalog
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ids, record, writer, params = _prepared(factory, store, base, document)
    from dataclasses import replace

    async def exercise():
        with pytest.raises(ArtifactStoreError):
            async with factory() as session, session.begin():
                await writer.register_source(
                    session,
                    source_revision_id=params["source_revision_id"],
                    ids=ids,
                    source=replace(record, sha256="f" * 64),
                    media_type="application/pdf",
                    source_kind=SourceKind.LOCAL_FILE,
                )
        async with factory() as session:
            assert await session.scalar(select(func.count()).select_from(SourceRevision)) == 0

    _run(exercise())


def test_additive_migration_round_trip_and_backfill(postgres_url):
    from tests.support.canonical import alembic_config

    config = alembic_config(postgres_url)
    command.upgrade(config, "e5d4966e2ece")
    engine = create_engine(postgres_url)
    base, doc, source, canonical = (uuid4() for _ in range(4))
    try:
        with engine.begin() as c:
            c.execute(
                text("INSERT INTO knowledge_bases(id,name) VALUES (:id,'test')"), {"id": base}
            )
            c.execute(
                text(
                    "INSERT INTO knowledge_documents(id,knowledge_base_id,source_kind,source_identity_sha256,display_name) VALUES (:id,:base,'local_file',:sha,'source.pdf')"
                ),
                {"id": doc, "base": base, "sha": "a" * 64},
            )
            c.execute(
                text(
                    "INSERT INTO knowledge_source_revisions(id,knowledge_base_id,document_id,sha256,size_bytes,artifact_ref) VALUES (:id,:base,:doc,:sha,1,'source/original.pdf')"
                ),
                {"id": source, "base": base, "doc": doc, "sha": "a" * 64},
            )
            c.execute(
                text(
                    "INSERT INTO knowledge_canonical_revisions(id,source_revision_id,parser_version,normalizer_version,manifest_sha256) VALUES (:id,:source,'p','n',:sha)"
                ),
                {"id": canonical, "source": source, "sha": "b" * 64},
            )
        command.upgrade(config, "a10c94e21b76")
        with engine.connect() as c:
            row = c.execute(
                text(
                    "SELECT document_id,revision_number FROM knowledge_canonical_revisions WHERE id=:id"
                ),
                {"id": canonical},
            ).one()
            assert tuple(row) == (doc, 1)
        with pytest.raises(DBAPIError), engine.begin() as c:
            c.execute(
                text("UPDATE knowledge_canonical_revisions SET revision_number=2 WHERE id=:id"),
                {"id": canonical},
            )
        command.downgrade(config, "e5d4966e2ece")
        command.upgrade(config, "a10c94e21b76")
        with engine.connect() as c:
            assert c.scalar(text("SELECT count(*) FROM knowledge_source_revisions")) == 1
    finally:
        engine.dispose()


def test_fragment_effective_body_and_visual_provenance_roundtrip(setup_catalog, tmp_path):
    from src.modules.knowledge.ingestion.stages.normalize import (
        MinerUNormalizer,
        SegmentRepresentation,
    )
    from src.modules.knowledge.management import body_view
    from src.modules.knowledge.representation.canonical import _reference, canonical_from_normalized
    from src.modules.knowledge.retrieval.contracts import UnknownLocation

    _engine, factory, base, document = setup_catalog
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=4096)
    ids, record, writer, params = _prepared(factory, store, base, document)
    segment = SegmentRepresentation(
        segment_id="x",
        source_file="content_list_v2.json",
        source_format="content_list_v2",
        blocks=[
            {"type": "table", "table_body": "OWNER SECRET SAME", "page_idx": 0},
            {"type": "table", "page_idx": 1},
        ],
        page_map={0: 0, 1: 1},
        core_original_pages=frozenset({0, 1}),
        table_merge_owner_ordinals={1: 0},
    )
    normalized = MinerUNormalizer(ids.version_id, {}).normalize((segment,)).blocks
    bodies = tuple(
        canonical_from_normalized(b, location=UnknownLocation(kind="unknown")) for b in normalized
    )
    params["blocks"] = bodies

    async def exercise():
        async with factory.begin() as session:
            await writer.register_source(
                session,
                source_revision_id=params["source_revision_id"],
                ids=ids,
                source=record,
                media_type="application/pdf",
                source_kind=SourceKind.LOCAL_FILE,
            )
        first = writer.materialize(**params)
        async with factory.begin() as session:
            await writer.persist(session, manifest=first)
        disabled = canonical_from_content(
            block_id=bodies[1].block.block_id,
            content=KnowledgeTableContent(),
            prior=bodies[1],
            enabled=False,
            deleted=False,
            revision=2,
            mutation_id=uuid4(),
            prior_canonical_revision_id=ids.version_id,
        )
        next_params = params | {
            "canonical_revision_id": uuid4(),
            "source_reference": _reference(first.source),
            "blocks": (bodies[0], disabled),
            "parent_canonical_revision_id": ids.version_id,
        }
        changed = writer.materialize(**next_params)
        async with factory.begin() as session:
            row = await writer.persist(session, manifest=changed)
        reader = CanonicalReader(factory, store)
        loaded = await reader.load_manifest(row)
        current = reader.verify_materialized(loaded)
        assert current[0].block.text is None
        assert current[0].block.source_aggregate.text == "OWNER SECRET SAME"
        assert current[0].source_semantic_sha256 == bodies[0].source_semantic_sha256
        assert body_view(current[0], document_id=document, ordinal=0).content.html is None
        assert writer.materialize(**next_params).to_bytes() == changed.to_bytes()
        async with factory.begin() as session:
            assert (await writer.persist(session, manifest=changed)).id == row.id

    _run(exercise())
