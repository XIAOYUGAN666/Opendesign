import json
from uuid import uuid4

from alembic import command
from pypdf import PdfWriter

from src.modules.knowledge.crud import current_canonical
from src.modules.knowledge.enums import IngestionStage
from src.modules.knowledge.ingestion.compilation.contracts import (
    CompilationPlan,
    CompilationTemplate,
)
from src.modules.knowledge.ingestion.stages.compile import DocumentCompiler
from src.modules.knowledge.models import KnowledgeBase, KnowledgeIngestionJob
from src.modules.knowledge.representation.builder import read_compilation
from src.modules.knowledge.schemas import (
    DocumentReprocessingCommand,
    VersionedLocalFileIngestionRequest,
)
from tests.integration.knowledge.test_actual_ingestion import Provider, sealed_generation, setup
from tests.integration.knowledge.test_canonical_catalog import config, run


class Extractor:
    fail = True

    async def extract(self, model, instruction, passage, *, images):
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
        engine, factory, store, *_, service, _runner, pipeline = parts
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
            products = read_compilation(store, artifact)
            assert [product.template.kind for product in products] == ["page_index", "wiki"]
            assert products[1].records[0].sources[0].quote == "Complete engineering statement"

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
        finally:
            await engine.dispose()

    run(exercise())
