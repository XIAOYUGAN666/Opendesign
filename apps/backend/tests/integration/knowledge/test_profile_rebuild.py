from uuid import uuid4

from alembic import command
from pypdf import PdfWriter

from src.modules.knowledge.composition import EmbeddingBatch
from src.modules.knowledge.crud import current_canonical
from src.modules.knowledge.enums import IngestionStage
from src.modules.knowledge.indexing.profile import DenseEncoding, KnowledgeIndexProfile
from src.modules.knowledge.indexing.rebuild import IndexProfileCoordinator
from src.modules.knowledge.indexing.stage import IndexProjectionStage
from src.modules.knowledge.models import KnowledgeBase, KnowledgeIngestionJob
from src.modules.knowledge.schemas import VersionedLocalFileIngestionRequest
from tests.integration.knowledge.test_actual_ingestion import setup
from tests.integration.knowledge.test_canonical_catalog import config, run


class Encoder:
    def __init__(self):
        self.fail_after = None
        self.calls = 0

    async def embed_dense(self, items, *, encoding, query, guard=None):
        self.calls += 1
        if self.fail_after is not None and self.calls >= self.fail_after:
            return EmbeddingBatch({}, {item.id: "synthetic" for item in items})
        return EmbeddingBatch(
            {item.id: (1.0,) * encoding.dimensions for item in items},
            {},
        )


class Index:
    def __init__(self):
        self.points = {}

    async def put(self, profile, points, *, guard=None):
        for point in points:
            self.points[point.id] = point.payload
        return tuple(point.id for point in points)

    async def remove_points(self, collection, ids):
        for identifier in ids:
            self.points.pop(identifier, None)


def test_rebuild_changes_the_library_profile_only_after_every_revision_succeeds(
    postgres_url, tmp_path
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, store, reader, *_, service, runner, pipeline = await setup(
            postgres_url, tmp_path
        )
        encoder, index = Encoder(), Index()
        stage = IndexProjectionStage(factory, store, reader, index, encoder)
        runner.coordinator.hybrid_index = stage
        profiles = IndexProfileCoordinator(factory, stage)
        try:
            base = uuid4()
            async with factory.begin() as session:
                session.add(KnowledgeBase(id=base, name="rebuild"))
            original = KnowledgeIndexProfile(
                encoding=DenseEncoding(dimensions=2, compatibility_space="verified")
            )
            assert (await profiles.request(base, original, uuid4())).active == original

            async def ingest(width):
                source = tmp_path / f"{width}.pdf"
                pdf = PdfWriter()
                pdf.add_blank_page(width=width, height=40)
                pdf.write(source)
                (job,) = await service.accept_local_files(
                    base,
                    VersionedLocalFileIngestionRequest(
                        idempotency_key=uuid4(),
                        files=({"ordinal": 0, "selected_path": str(source)},),
                    ),
                )
                await pipeline.run(job.id)
                async with factory() as session:
                    saved = await session.get(KnowledgeIngestionJob, job.id)
                    assert saved.stage == IngestionStage.PUBLISHED, saved.safe_error_category
                    canonical = await current_canonical(session, job.document_id)
                    return canonical.id, canonical.source_revision_id

            revisions = (await ingest(32), await ingest(35))
            before = encoder.calls
            compatible = KnowledgeIndexProfile(
                encoding=DenseEncoding(
                    model="same-space-alias",
                    dimensions=2,
                    compatibility_space="verified",
                )
            )
            assert (await profiles.request(base, compatible, uuid4())).active == compatible
            assert encoder.calls == before
            rebuild = KnowledgeIndexProfile(encoding=DenseEncoding(model="new-space", dimensions=2))
            failed_id = uuid4()
            pending = await profiles.request(base, rebuild, failed_id)
            assert pending.active == compatible and pending.state == "queued"
            encoder.fail_after = before + 2
            await profiles.run(failed_id)
            failed = await profiles.read(base, failed_id)
            assert failed.active == compatible and failed.state == "failed"
            assert encoder.calls == before + 2

            encoder.fail_after = None
            retry_id = uuid4()
            assert (await profiles.request(base, rebuild, retry_id)).active == compatible
            await profiles.run(retry_id)
            applied = await profiles.read(base, retry_id)
            assert applied.active == rebuild and applied.state == "applied"
            assert encoder.calls == before + 3
            reindexed = [
                value
                for value in index.points.values()
                if value["encoding_id"] == rebuild.encoding_id
            ]
            assert {
                (value["canonical_revision_id"], value["source_revision_id"]) for value in reindexed
            } == {(str(canonical), str(source)) for canonical, source in revisions}
            assert {value["kind"] for value in reindexed} == {"chunk", "metadata"}
        finally:
            await engine.dispose()

    run(exercise())
