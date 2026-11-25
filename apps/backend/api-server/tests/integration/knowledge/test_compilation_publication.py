import json
from uuid import uuid4

from alembic import command
from pypdf import PdfWriter

from src.modules.knowledge.crud import current_canonical
from src.modules.knowledge.enums import IngestionStage
from src.modules.knowledge.indexing.stage import IndexProjectionStage
from src.modules.knowledge.ingestion.compilation.contracts import (
    CompilationPlan,
    CompilationTemplate,
)
from src.modules.knowledge.ingestion.stages.compile import DocumentCompiler
from src.modules.knowledge.models import KnowledgeBase, KnowledgeIngestionJob
from src.modules.knowledge.reading import KnowledgeReader
from src.modules.knowledge.representation.builder import read_compilation
from src.modules.knowledge.research import ResearchService
from src.modules.knowledge.retrieval.contracts import AllActiveGlobalScope
from src.modules.knowledge.retrieval.read_contracts import (
    ChunkReadRequest,
    ChunkReadTarget,
    DocumentArtifactsRequest,
)
from src.modules.knowledge.schemas import (
    DocumentReprocessingCommand,
    VersionedLocalFileIngestionRequest,
)
from tests.integration.knowledge.test_actual_ingestion import Provider, sealed_generation, setup
from tests.integration.knowledge.test_canonical_catalog import config, run
from tests.integration.knowledge.test_profile_rebuild import Encoder, Index
from tests.integration.knowledge.test_research_context import AGENT, CORRELATION


class Extractor:
    fail = True

    async def extract(self, model, instruction, passage, *, images, result_type=None):
        if self.fail:
            return "invalid JSON"
        (first, *_) = json.loads(passage)["source_chunks"]
        return json.dumps(
            [
                {
                    "key": "manual",
                    "title": "Engineering statement",
                    "page": "Manual",
                    "text": "Section",
                    "anchors": [
                        {"chunk_id": first["chunk_id"], "quote": "Complete engineering statement"}
                    ],
                }
            ]
        )


def test_compilation_is_published_as_a_unit_and_reprocessing_keeps_original_revision(
    postgres_url, tmp_path
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        extractor = Extractor()
        parts = await setup(
            postgres_url, tmp_path, compiler=DocumentCompiler(extractor, Provider())
        )
        engine, factory, store, canonical, *_, service, runner, pipeline = parts
        runner.coordinator.hybrid_index = IndexProjectionStage(
            factory, store, canonical, Index(), Encoder()
        )
        runner.coordinator.hybrid_only = True
        runner.publication.verify_hybrid = True
        reader = KnowledgeReader(factory, store, b"read-contract-test")
        research = ResearchService(factory, store)
        scope = AllActiveGlobalScope(kind="all_active_global")
        try:
            base = uuid4()
            async with factory.begin() as session:
                session.add(KnowledgeBase(id=base, name="compilation"))
            assert not (await service.get_compilation(base)).templates
            plan = CompilationPlan(
                templates=(
                    CompilationTemplate(kind="page_index"),
                    CompilationTemplate(kind="wiki"),
                )
            )
            await service.set_compilation(base, plan)
            src = tmp_path / "source.pdf"
            pdf = PdfWriter()
            pdf.add_blank_page(width=50, height=50)
            pdf.write(src)
            (accepted,) = await service.accept_local_files(
                base,
                VersionedLocalFileIngestionRequest(
                    idempotency_key=uuid4(),
                    files=({"ordinal": 0, "selected_path": str(src)},),
                ),
            )
            await service.set_compilation(base, CompilationPlan())
            await pipeline.run(accepted.id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, accepted.id)
                assert job.stage == IngestionStage.RETRYABLE_FAILED
                assert await current_canonical(session, accepted.document_id) is None
            extractor.fail = False
            await service.retry_ingestion(accepted.id, uuid4())
            await pipeline.run(accepted.id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, accepted.id)
                assert job.stage == IngestionStage.PUBLISHED, (
                    job.safe_error_category,
                    job.progress,
                )
                original = await current_canonical(session, accepted.document_id)
                manifest = await sealed_generation(session, job.id)
            artifact = next(
                ref
                for ref in manifest.asset_refs
                if ref.relative_path.endswith("/compilation.json")
            )
            assert runner.coordinator.indexing.store.upserts == 0
            products = read_compilation(store, artifact)
            assert [product.template.kind for product in products] == ["page_index", "wiki"]
            assert products[1].records[0].sources[0].quote == "Complete engineering statement"
            snapshot = await research.open_publication_snapshot(scope, CORRELATION, principal=AGENT)
            (member,) = snapshot.members
            assert set(member.artifact_kinds) == {"page_index", "wiki"}
            context = await research.load(snapshot.id, CORRELATION, principal=AGENT)
            address = {
                "canonical_revision_id": member.canonical_revision_id,
                "source_revision_id": member.source_revision_id,
            }
            result = await reader.document_artifacts(
                DocumentArtifactsRequest(correlation=CORRELATION, kind="wiki", **address), context
            )
            (wiki,) = result.items
            (source,) = wiki.record.sources
            target = ChunkReadTarget(
                **address,
                chunk_id=source.chunk_id,
                start=source.start,
                end=source.end,
                quote=source.quote,
            )
            read_request = ChunkReadRequest(correlation=CORRELATION, targets=(target,))
            read = await reader.read_chunks(read_request, context)
            assert read.items[0].primary.original
            assert read.items[0].primary.text == source.quote
            assert read.items[0].primary.locators
            public = await service.get_document_artifacts(
                base, accepted.document_id, member.canonical_revision_id, "wiki", 0, 20
            )
            assert public == result
            view = await service.source_view(
                base,
                accepted.document_id,
                member.canonical_revision_id,
                None,
                read.items[0].primary.locators[0].location,
            )
            assert view.version_id == member.canonical_revision_id
            assert view.located_chunk_id in {item.chunk_id for item in view.items}
            bad = target.model_copy(update={"quote": "fabricated quote"})
            assert (
                await reader.read_chunks(
                    read_request.model_copy(update={"targets": (bad,)}), context
                )
            ).items[0].primary is None

            key = uuid4()
            command = DocumentReprocessingCommand(document_ids=(accepted.document_id,))
            (new,) = await service.reprocess_documents(base, command, key)
            assert (await service.reprocess_documents(base, command, key))[0].id == new.id
            assert await service.get_compilation(base) == CompilationPlan()
            await pipeline.run(new.id)
            async with factory() as session:
                job = await session.get(KnowledgeIngestionJob, new.id)
                assert job.stage == IngestionStage.PUBLISHED, (
                    job.safe_error_category,
                    job.progress,
                )
                current = await current_canonical(session, accepted.document_id)
                assert current.id != original.id
                assert current.source_revision_id == original.source_revision_id
                published = await sealed_generation(session, job.id)
                assert not any(
                    ref.relative_path.endswith("/compilation.json") for ref in published.asset_refs
                )
            latest = await research.open_publication_snapshot(scope, CORRELATION, principal=AGENT)
            active = await research.load(latest.id, CORRELATION, principal=AGENT)
            assert (await reader.read_chunks(read_request, active)).items[0].primary is None
        finally:
            await engine.dispose()

    run(exercise())
