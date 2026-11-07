from __future__ import annotations

import pytest
from alembic import command

from src.modules.knowledge.enums import IngestionStage, KnowledgeErrorCategory
from src.modules.knowledge.models import KnowledgeIngestionJob
from tests.integration.knowledge.test_actual_ingestion import accept, setup
from tests.integration.knowledge.test_canonical_catalog import config, run


def test_ingestion_transition_logs_are_atomic_safe_and_not_checkpoint_noise(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def exercise():
        engine, factory, *_, service, _runner, _pipeline = await setup(postgres_url, tmp_path)
        try:
            identifier = await accept(factory, service, tmp_path)
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, identifier)
                initial = row.checkpoint_json.get("processing_logs", [])
                assert initial and initial[-1]["stage"] == "source_prepared"
                base, document = row.knowledge_base_id, row.document_id
            async with factory.begin() as session:
                row = await session.get(KnowledgeIngestionJob, identifier)
                row.checkpoint_json = {
                    **row.checkpoint_json,
                    "privateDiagnostic": "must-not-escape",
                }
            async with factory.begin() as session:
                row = await session.get(KnowledgeIngestionJob, identifier)
                saved = dict(row.checkpoint_json)
                row.checkpoint_json = {**saved, "generation_reservation": {"invalid": True}}
            assert len((await service.get_document_info(base, document)).logs) == len(initial)
            async with factory.begin() as session:
                row = await session.get(KnowledgeIngestionJob, identifier)
                row.checkpoint_json = saved
            with pytest.raises(RuntimeError, match="rollback"):
                async with factory.begin() as session:
                    row = await session.get(KnowledgeIngestionJob, identifier)
                    row.stage = IngestionStage.CANCELED
                    await session.flush()
                    raise RuntimeError("rollback")
            async with factory() as session:
                row = await session.get(KnowledgeIngestionJob, identifier)
                assert row.stage == IngestionStage.SOURCE_PREPARED
                assert row.checkpoint_json["processing_logs"] == initial
            async with factory.begin() as session:
                row = await session.get(KnowledgeIngestionJob, identifier)
                row.stage = IngestionStage.RETRYABLE_FAILED
                row.safe_error_category = KnowledgeErrorCategory.QDRANT_UNAVAILABLE
            info = await service.get_document_info(base, document)
            assert len(info.logs) == len(initial) + 1
            assert info.logs[-1].stage == IngestionStage.RETRYABLE_FAILED
            assert info.logs[-1].error_category == KnowledgeErrorCategory.QDRANT_UNAVAILABLE
            assert "must-not-escape" not in info.model_dump_json()
            assert set(info.logs[-1].model_dump(by_alias=True)) == {
                "time",
                "stage",
                "attempt",
                "errorCategory",
            }
            async with factory.begin() as session:
                row = await session.get(KnowledgeIngestionJob, identifier)
                row.checkpoint_json = {**row.checkpoint_json, "processing_logs": initial * 500}
                row.attempt += 1
            recent = await service.get_document_info(base, document)
            assert len(recent.logs) == 1000
            assert recent.logs[-1].attempt == 2
        finally:
            await engine.dispose()

    run(exercise())
