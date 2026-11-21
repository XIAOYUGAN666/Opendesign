import asyncio
from uuid import uuid4

import pytest
from alembic import command
from pypdf import PdfWriter
from sqlalchemy import select

from src.modules.knowledge.crud import current_canonical
from src.modules.knowledge.deletion import KnowledgeDeletionCoordinator
from src.modules.knowledge.enums import IngestionStage, KnowledgeErrorCategory
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.indexing.stage import IndexProjectionStage
from src.modules.knowledge.integrations.qdrant import QdrantIntegrationError
from src.modules.knowledge.models import (
    KnowledgeBase,
    KnowledgeCitationRetention,
    KnowledgeCompilationChange,
    KnowledgeIndexProjection,
    KnowledgeIngestionJob,
)
from src.modules.knowledge.research import ResearchService
from src.modules.knowledge.retrieval.contracts import AllActiveGlobalScope
from src.modules.knowledge.schemas import KnowledgeChunkQuery, VersionedLocalFileIngestionRequest
from tests.integration.knowledge.test_actual_ingestion import setup
from tests.integration.knowledge.test_canonical_catalog import config, run
from tests.integration.knowledge.test_profile_rebuild import Encoder, Index
from tests.integration.knowledge.test_research_context import AGENT, CORRELATION


class InterruptibleIndex(Index):
    def __init__(self):
        super().__init__()
        self.failure = False
        self.blocked = False
        self.started = asyncio.Event()
        self.proceed = asyncio.Event()

    async def put(self, profile, points, *, guard=None):
        self.points[points[0].id] = points[0].payload
        if self.failure:
            raise QdrantIntegrationError(KnowledgeErrorCategory.QDRANT_WRITE_FAILED)
        if self.blocked:
            self.started.set()
            await self.proceed.wait()
        if guard is not None:
            await guard()
        return await super().put(profile, points)


@pytest.mark.parametrize("interruption", ["partial_qdrant_write", "cancel", "precommit_failure"])
def test_document_publication_retries_without_exposing_or_erasing_the_wrong_revision(
    postgres_url, tmp_path, interruption, monkeypatch,
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, store, reader, _, _, _, legacy_index, service, runner, pipeline = await setup(postgres_url, tmp_path)
        index = InterruptibleIndex()
        stage = IndexProjectionStage(factory, store, reader, index, Encoder())
        runner.coordinator.hybrid_index = stage
        runner.publication.verify_hybrid = True
        research = ResearchService(factory, store)
        scope = AllActiveGlobalScope(kind="all_active_global")
        base = uuid4()

        async def admit(width, replace=None):
            path = tmp_path / f"{width}.pdf"
            document = PdfWriter()
            document.add_blank_page(width=width, height=50)
            document.write(path)
            (job,) = await service.accept_local_files(
                base, VersionedLocalFileIngestionRequest(
                    idempotency_key=uuid4(), files=({"ordinal": 0, "selected_path": str(path)},),
                    replace_document_id=replace,
                )
            )
            return job

        async def snapshot():
            return await research.open_publication_snapshot(scope, CORRELATION, principal=AGENT)

        try:
            async with factory.begin() as session:
                session.add(KnowledgeBase(id=base, name="publication"))
            initial = await admit(30)
            await pipeline.run(initial.id)
            before = await snapshot()
            assert len(before.members) == len(before.libraries) == 1
            old = before.members[0]
            assert old.metadata_revision == 0
            old_points = set(index.points)
            assert old_points

            replacement = await admit(35, initial.document_id)
            if interruption == "precommit_failure":
                publish = runner.publication.publish_generation_in_transaction

                async def fail_after_writing(*args, **kwargs):
                    await publish(*args, **kwargs)
                    raise OSError("synthetic rollback before the transaction commits")

                async with asyncio.TaskGroup() as tasks:
                    with monkeypatch.context() as mock:
                        mock.setattr(
                            runner.publication, "publish_generation_in_transaction", fail_after_writing
                        )
                        work = tasks.create_task(pipeline.run(replacement.id))
                        await work
            elif interruption == "cancel":
                index.blocked = True
                async with asyncio.TaskGroup() as tasks:
                    tasks.create_task(pipeline.run(replacement.id))
                    await asyncio.wait_for(index.started.wait(), timeout=10)
                    await service.cancel_ingestion(replacement.id, uuid4())
                    index.proceed.set()
                index.blocked = False
            else:
                index.failure = True
                await pipeline.run(replacement.id)
                index.failure = False

            assert (await snapshot()).members == before.members
            assert old_points <= index.points.keys()
            assert set(index.points) - old_points
            await stage.recover_cleanup()
            assert set(index.points) == old_points
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, replacement.id)
                assert job.stage != IngestionStage.PUBLISHED
                assert (await current_canonical(session, initial.document_id)).id == old.canonical_revision_id

            if interruption == "precommit_failure":
                # Terminal integrity failures can resume from their verified index checkpoint.
                assert job.stage == IngestionStage.TERMINAL_FAILED
            await service.retry_ingestion(replacement.id, uuid4())
            await pipeline.run(replacement.id)
            # The worker can restart after SQL commit, before cleanup.
            await pipeline.run(replacement.id)
            after = await snapshot()
            assert len(after.members) == 1
            new = after.members[0]
            assert new.canonical_revision_id != old.canonical_revision_id
            assert new.source_revision_id != old.source_revision_id
            with pytest.raises(KnowledgeSearchFailure):
                await research.load(before.id, CORRELATION, principal=AGENT)
            await stage.recover_cleanup()
            await stage.recover_cleanup()
            assert not old_points.intersection(index.points)
            assert {value["canonical_revision_id"] for value in index.points.values()} == {
                str(new.canonical_revision_id)
            }
            async with factory.begin() as session:
                events = tuple(await session.scalars(select(KnowledgeCompilationChange)))
                assert len(events) == 2
                assert any(event.previous_revision_id == old.canonical_revision_id for event in events)
                rows = tuple(await session.scalars(select(KnowledgeIndexProjection)))
                assert len(rows) == 1 and rows[0].confirmed and not rows[0].cleanup_pending
                session.add(KnowledgeCitationRetention(canonical_revision_id=old.canonical_revision_id))
            historical = await service.list_chunks(
                base, initial.document_id, KnowledgeChunkQuery(version_id=old.canonical_revision_id)
            )
            assert historical.items
            assert not historical.items[0].editable_fields
            if interruption == "partial_qdrant_write":
                async def delete_document(*args, **kwargs):
                    return None

                monkeypatch.setattr(legacy_index, "delete_document", delete_document, raising=False)
                deletion = KnowledgeDeletionCoordinator(
                    factory, store, legacy_index, runner.coordinator, runner.publication,
                    profile=runner.profile,
                )
                deleted = await deletion.request_document_delete(base, initial.document_id)
                assert deleted.state == "deleted"
                assert (await snapshot()).members == ()
                assert not index.points
                assert (await service.get_download(base, initial.document_id, old.canonical_revision_id)).version_id == old.canonical_revision_id
                assert (await service.list_chunks(
                    base, initial.document_id, KnowledgeChunkQuery(version_id=old.canonical_revision_id)
                )).items == historical.items
        finally:
            await engine.dispose()

    run(exercise())
