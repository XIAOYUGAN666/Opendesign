from uuid import uuid4

import pytest
from alembic import command
from PIL import Image
from pypdf import PdfWriter
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.models import (
    CanonicalBrowseProjection,
    KnowledgeBase,
    KnowledgeIngestionJob,
)
from src.modules.knowledge.research import ResearchService
from src.modules.knowledge.retrieval.contracts import AllActiveGlobalScope
from src.modules.knowledge.schemas import (
    KnowledgeBasePatch,
    KnowledgeChunkQuery,
    VersionedLocalFileIngestionRequest,
)
from src.modules.knowledge.service import KnowledgeService
from tests.integration.knowledge.test_actual_ingestion import setup
from tests.integration.knowledge.test_actual_revisions import edit, ingested, publisher, submit
from tests.integration.knowledge.test_canonical_catalog import config, run
from tests.integration.knowledge.test_generation_coordinator import fixture
from tests.integration.knowledge.test_research_context import AGENT, CORRELATION, _published


def test_publication_snapshot_preserves_original_and_processing_versions(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, store, _, _, coordinator = await fixture(postgres_url, tmp_path)
        try:
            owner = ResearchService(factory, store)
            scope = AllActiveGlobalScope(kind="all_active_global")
            empty = await owner.open_publication_snapshot(scope, CORRELATION, principal=AGENT)
            assert empty.members == ()
            assert empty.index is None

            canonical, manifest, base = await _published(factory, store, coordinator)
            snapshot = await owner.open_publication_snapshot(scope, CORRELATION, principal=AGENT)
            assert snapshot.index is not None
            assert snapshot.index.collection == "knowledge_document_revisions_v1"
            assert snapshot.index.generation_id == manifest.generation_id
            assert snapshot.index.profile == manifest.profile
            assert len(snapshot.members) == 1
            member = snapshot.members[0]
            assert member.knowledge_base_id == base
            assert member.document_id == canonical.document_id
            assert member.source_revision_id == canonical.source_revision_id
            assert member.canonical_revision_id == canonical.id
            assert snapshot.expires_at > empty.expires_at
            lease = await owner.load(snapshot.id, CORRELATION, principal=AGENT)
            assert lease.members[0].canonical_revision_id == member.canonical_revision_id
        finally:
            await engine.dispose()

    run(exercise())


def test_reprocessing_keeps_previous_chunk_location_and_revokes_active_snapshot(
    postgres_url, tmp_path
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, store, _, _, _, _, _, owner, _, _ = parts
        try:
            job, original, manifest = await ingested(parts, tmp_path)
            base, document = job.knowledge_base_id, job.document_id
            research = ResearchService(factory, store)
            scope = AllActiveGlobalScope(kind="all_active_global")
            initial = await research.open_publication_snapshot(scope, CORRELATION, principal=AGENT)
            before = await owner.list_chunks(base, document, KnowledgeChunkQuery())
            chunk_id = manifest.blocks[0].block_id
            operation = await submit(parts, job, edit(chunk_id, "Updated source projection"))
            await publisher(parts).run_revision(operation)

            current = await research.open_publication_snapshot(scope, CORRELATION, principal=AGENT)
            assert current.members[0].canonical_revision_id != original.id
            assert current.members[0].source_revision_id == original.source_revision_id
            with pytest.raises(KnowledgeSearchFailure) as stale:
                await research.load(initial.id, CORRELATION, principal=AGENT)
            assert stale.value.details == {"code": "research_context_stale"}

            historical = await owner.list_chunks(
                base, document, KnowledgeChunkQuery(version_id=original.id)
            )
            updated = await owner.list_chunks(base, document, KnowledgeChunkQuery())
            old_chunk = next(item for item in historical.items if item.chunk_id == chunk_id)
            old_view = next(item for item in before.items if item.chunk_id == chunk_id)
            new_chunk = next(item for item in updated.items if item.chunk_id == chunk_id)
            assert old_chunk.version_id == original.id
            assert old_chunk.content == old_view.content
            assert old_chunk.source_links == old_view.source_links
            assert not old_chunk.editable_fields
            assert new_chunk.content != old_chunk.content
        finally:
            await engine.dispose()

    run(exercise())


def test_same_name_upload_and_explicit_replacement(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")
    source = tmp_path / "sample.png"
    Image.new("RGB", (3, 3), "white").save(source)

    async def exercise():
        engine = create_async_engine(postgres_url)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            base_id = uuid4()
            async with factory.begin() as session:
                session.add(
                    KnowledgeBase(id=base_id, name="revision contract", chunk_template="laws")
                )
            owner = KnowledgeService(
                factory, ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024 * 1024)
            )

            async def upload(replace_document_id=None, *, key=None):
                request = VersionedLocalFileIngestionRequest(
                    idempotency_key=key or uuid4(),
                    files=({"ordinal": 0, "selected_path": str(source)},),
                    replace_document_id=replace_document_id,
                )
                (result,) = await owner.accept_local_files(base_id, request)
                return result

            key = uuid4()
            first = await upload(key=key)
            assert (await upload(key=key)).id == first.id
            assert first.document_id is not None
            await owner.patch_base(base_id, KnowledgeBasePatch(chunk_template="general"))
            second = await upload()
            assert second.document_id != first.document_id
            assert second.display_name != first.display_name

            Image.new("RGB", (3, 3), "black").save(source)
            applied = await owner.set_document_chunking(base_id, first.document_id, "picture")
            assert applied.effective.name == "picture"
            replaced = await upload(first.document_id)
            assert replaced.document_id == first.document_id
            assert replaced.display_name == first.display_name
            async with factory() as session:
                jobs = [
                    await session.get(KnowledgeIngestionJob, item.id)
                    for item in (first, second, replaced)
                ]
                revisions = set()
                plans = []
                for job in jobs:
                    assert job is not None and job.source_revision_id and job.chunking_plan
                    revisions.add(job.source_revision_id)
                    plans.append(job.chunking_plan["name"])
            assert len(revisions) == 3
            assert plans == ["picture", "general", "picture"]
        finally:
            await engine.dispose()

    run(exercise())


def test_file_list_templates_follow_configuration_and_published_revision(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        parts = await setup(postgres_url, tmp_path)
        engine, factory, _, _, _, _, _, _, owner, _, _ = parts
        try:
            base = uuid4()
            async with factory.begin() as session:
                session.add(KnowledgeBase(id=base, name="Template projection"))
            pdf = PdfWriter()
            pdf.add_blank_page(30, 40)
            path = tmp_path / "template.pdf"
            pdf.write(path)
            (job,) = await owner.accept_local_files(
                base,
                VersionedLocalFileIngestionRequest(
                    idempotency_key=uuid4(), files=({"ordinal": 0, "selected_path": str(path)},)
                ),
            )
            doc = job.document_id
            await parts[-1].run(job.id)
            (published,) = await owner.list_documents(base)
            assert published.published_template == "general"
            async with factory.begin() as session:
                cached = await session.get(CanonicalBrowseProjection, published.current_version_id)
                cached.payload = {k: cached.payload[k] for k in ("inventory_status", "blocks")}
            await owner.patch_base(base, KnowledgeBasePatch(chunk_template="laws"))
            (row,) = (await owner.get_base(base)).documents
            assert (row.effective_template, row.published_template) == ("laws", "general")
            await owner.set_document_chunking(base, doc, "manual")
            (row,) = await owner.list_documents(base)
            assert (row.effective_template, row.published_template) == ("manual", "general")
            await owner.set_document_chunking(base, doc, None)
            assert (await owner.get_document(base, doc)).effective_template == "laws"
        finally:
            await engine.dispose()

    run(exercise())
