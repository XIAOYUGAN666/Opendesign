import json
from uuid import uuid4

import pytest
from alembic import command
from pypdf import PdfWriter

from src.modules.knowledge.enums import IngestionStage
from src.modules.knowledge.exceptions import KnowledgeMetadataInvalid, KnowledgeRevisionConflict
from src.modules.knowledge.ingestion.stages.enrich import (
    EnrichmentPlan,
    ExtractionOption,
    MetadataField,
    Transformer,
)
from src.modules.knowledge.models import KnowledgeBase, KnowledgeIngestionJob
from src.modules.knowledge.schemas import (
    DocumentMetadataBatch,
    DocumentMetadataBatchItem,
    VersionedLocalFileIngestionRequest,
)
from tests.integration.knowledge.test_actual_ingestion import setup
from tests.integration.knowledge.test_canonical_catalog import config, run


class Extractor:
    year = 2025

    async def extract(self, model, instruction, passage, *, images, result_type=None):
        assert "Complete engineering statement" in passage
        return json.dumps({"year": self.year, "region": "自动地区"})


def test_read_published_metadata_and_atomic_manual_updates_survive_replacement(
    postgres_url, tmp_path
):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        extractor = Extractor()
        engine, factory, *_, service, _runner, pipeline = await setup(
            postgres_url, tmp_path, transformer=Transformer(extractor)
        )
        base = uuid4()
        src = tmp_path / "source.pdf"
        plan = EnrichmentPlan(
            metadata=ExtractionOption(enabled=True),
            metadata_fields={
                "year": MetadataField(kind="integer"),
                "region": MetadataField(kind="text"),
            },
        )

        async def intake(width, *, replaced=None):
            pdf = PdfWriter()
            pdf.add_blank_page(width=width, height=40)
            pdf.write(src)
            (accepted,) = await service.accept_local_files(
                base,
                VersionedLocalFileIngestionRequest(
                    idempotency_key=uuid4(),
                    files=({"ordinal": 0, "selected_path": str(src)},),
                    replace_document_id=replaced,
                ),
            )
            return accepted

        async def edit(*items):
            return await service.patch_document_metadata(
                base, DocumentMetadataBatch(documents=items)
            )

        try:
            async with factory.begin() as session:
                session.add(KnowledgeBase(id=base, name="metadata"))
            assert not (await service.get_enrichment(base)).enabled
            await service.set_enrichment(
                base, plan.model_copy(update={"metadata": ExtractionOption()})
            )
            first = await intake(31)
            one = DocumentMetadataBatchItem(document_id=first.document_id, values={"year": 2021})
            (view,) = await edit(one)
            assert view.values == {"year": 2021}
            assert view.canonical_revision_id is None
            assert view.revision == 1

            await service.set_enrichment(base, plan)
            second = await intake(32)
            await service.set_enrichment(
                base, plan.model_copy(update={"metadata": ExtractionOption()})
            )
            await pipeline.run(first.id)
            await pipeline.run(second.id)
            async with factory() as session:
                assert (
                    await session.get(KnowledgeIngestionJob, first.id)
                ).stage == IngestionStage.PUBLISHED
                assert (
                    await session.get(KnowledgeIngestionJob, second.id)
                ).stage == IngestionStage.PUBLISHED
            first_before = await service.get_document_metadata(base, first.document_id)
            second_before = await service.get_document_metadata(base, second.document_id)
            assert first_before.values == {"year": 2021}
            assert first_before.canonical_revision_id is not None
            assert second_before.values == {"year": 2025, "region": "自动地区"}
            two = DocumentMetadataBatchItem(document_id=second.document_id, values={"year": 2022})
            with pytest.raises(KnowledgeMetadataInvalid):
                await edit(one, two.model_copy(update={"values": {"year": "wrong"}}))
            assert await service.get_document_metadata(base, second.document_id) == second_before
            assert await service.get_document_metadata(base, first.document_id) == first_before
            with pytest.raises(KnowledgeRevisionConflict):
                await edit(one.model_copy(update={"expected_revision": 0}))
            one = one.model_copy(update={"values": {"year": 2020}})
            first_changed, second_changed = await edit(one, two)
            assert first_changed.values == {"year": 2020}
            assert second_changed.values == {"year": 2022, "region": "自动地区"}

            await service.set_enrichment(base, plan)
            extractor.year = 2030
            replacement = await intake(34, replaced=second.document_id)
            await pipeline.run(replacement.id)
            current = await service.get_document_metadata(base, second.document_id)
            assert current.values == second_changed.values
            assert current.canonical_revision_id != second_changed.canonical_revision_id
            (cleared,) = await edit(two.model_copy(update={"values": {"year": None}}))
            assert cleared.values == {"year": 2030, "region": "自动地区"}
            assert cleared.manual_fields == ()
        finally:
            await engine.dispose()

    run(exercise())
