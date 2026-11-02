from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import uvicorn_selector_event_loop_factory
from src.infrastructure.config.settings import Settings
from src.infrastructure.database.session import create_session_factory
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.enums import IngestionStage, KnowledgeErrorCategory
from src.modules.knowledge.ingestion.checkpoints import IngestionCheckpoint
from src.modules.knowledge.ingestion.pipeline import (
    CoverageSummary,
    KnowledgePipeline,
    PipelineAdvance,
    PipelineCheckpointVerifier,
    PipelineStageFailure,
)

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]


def _config(database_url: str) -> Config:
    config = Config(str(WORKSPACE_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def _settings(database_url: str, data_dir: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=database_url,
        api_server_public_token="public-token-for-integration-tests",
        api_server_tauri_token="tauri-token-for-integration-tests",
        api_server_agent_token="agent-token-for-integration-tests",
        api_server_data_dir=str(data_dir),
        api_server_allowed_origins="http://localhost:3000",
    )


class _Runner:
    def __init__(self, before_publish=None, artifacts=()):
        self.artifacts = artifacts
        self.before_publish = before_publish

    async def advance(self, job):
        if job.stage == IngestionStage.QDRANT_STAGED:
            return PipelineAdvance(
                next_stage=IngestionStage.COVERAGE_VERIFIED,
                progress=95,
                checkpoint=IngestionCheckpoint(
                    stage=IngestionStage.COVERAGE_VERIFIED,
                    artifacts=self.artifacts,
                    counts={"blockCount": 2, "chunkCount": 2, "pointCount": 2},
                    vector_names=("text_dense", "text_sparse"),
                    point_ids=(UUID(int=101), UUID(int=102)),
                ),
            )
        if self.before_publish is not None:
            self.before_publish()
        return PipelineAdvance(
            next_stage=IngestionStage.PUBLISHED,
            progress=100,
            checkpoint=IngestionCheckpoint(stage=IngestionStage.PUBLISHED),
            publication=CoverageSummary(block_count=2, chunk_count=2, point_count=2),
        )


@pytest.mark.parametrize("interrupt", [None, "cancel", "retry_generation"])
def test_pipeline_atomically_switches_current_version_after_coverage(
    postgres_url: str, tmp_path: Path, interrupt: str | None
) -> None:
    command.upgrade(_config(postgres_url), "head")
    engine = create_engine(postgres_url)
    base_id, document_id, old_version_id, new_version_id, job_id = (uuid4() for _ in range(5))
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM knowledge_deletion_jobs"))
        connection.execute(text("DELETE FROM knowledge_ingestion_jobs"))
        connection.execute(text("UPDATE knowledge_documents SET current_version_id = NULL"))
        connection.execute(text("DELETE FROM knowledge_document_versions"))
        connection.execute(text("DELETE FROM knowledge_documents"))
        connection.execute(text("DELETE FROM knowledge_bases"))
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name,state) VALUES (:id,'Base','active')"),
            {"id": base_id},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_documents "
                "(id,knowledge_base_id,source_kind,source_identity_sha256,display_name,state) "
                "VALUES (:id,:base,'local_file',:sha,'beam.pdf','active')"
            ),
            {"id": document_id, "base": base_id, "sha": "a" * 64},
        )
        for version_id, number, state in (
            (old_version_id, 1, "published"),
            (new_version_id, 2, "pending"),
        ):
            connection.execute(
                text(
                    "INSERT INTO knowledge_document_versions "
                    "(id,document_id,version_number,source_sha256,content_fingerprint_sha256,"
                    "source_mime_type,source_size_bytes,mineru_model,mineru_output_version,"
                    "artifact_manifest_sha256,publish_state,published_at) "
                    "VALUES (:id,:document,:number,:sha,:sha,'application/pdf',4,'vlm','v1',"
                    ":sha,:state,:published_at)"
                ),
                {
                    "id": version_id,
                    "document": document_id,
                    "number": number,
                    "sha": "b" * 64,
                    "state": state,
                    "published_at": datetime.now(UTC) if state == "published" else None,
                },
            )
        connection.execute(
            text("UPDATE knowledge_documents SET current_version_id=:version WHERE id=:id"),
            {"version": old_version_id, "id": document_id},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_ingestion_jobs "
                "(id,knowledge_base_id,document_id,version_id,source_kind,idempotency_key,"
                "display_name,stage,progress,attempt) "
                "VALUES (:id,:base,:document,:version,'local_file',:key,'beam.pdf',"
                "'qdrant_staged',90,1)"
            ),
            {
                "id": job_id,
                "base": base_id,
                "document": document_id,
                "version": new_version_id,
                "key": uuid4(),
            },
        )

    session_factory = create_session_factory(_settings(postgres_url, tmp_path))
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)

    def interrupt_attempt():
        with engine.begin() as connection:
            if interrupt == "cancel":
                connection.execute(
                    text(
                        "UPDATE knowledge_ingestion_jobs SET stage='canceled',cancel_requested_at=now() WHERE id=:id"
                    ),
                    {"id": job_id},
                )
            elif interrupt == "retry_generation":
                connection.execute(
                    text(
                        "UPDATE knowledge_ingestion_jobs SET generation=gen_random_uuid() WHERE id=:id"
                    ),
                    {"id": job_id},
                )

    import json
    from io import BytesIO
    from pathlib import PurePosixPath

    from src.modules.knowledge.artifacts.manifest import write_publication_manifest
    from src.modules.knowledge.artifacts.store import ArtifactIds
    from src.modules.knowledge.ingestion.checkpoints import CheckpointArtifact

    ids = ArtifactIds(base_id, document_id, new_version_id)
    initial = store.write_manifest(ids, ())
    record = store.write_immutable(
        ids,
        PurePosixPath("manifests/management.json"),
        BytesIO(
            json.dumps(
                {
                    "chunks": [
                        {
                            "chunk_id": str(UUID(int=101 + i)),
                            "revision": 1,
                            "ordinal": i,
                            "content": {"kind": "text_chunk", "text": "synthetic"},
                        }
                        for i in range(2)
                    ]
                }
            ).encode()
        ),
    )
    publication = write_publication_manifest(store, ids, initial.sha256, (record,))
    artifacts = tuple(
        CheckpointArtifact(
            relative_path=str(item.relative_path), size_bytes=item.size_bytes, sha256=item.sha256
        )
        for item in (record, publication)
    )
    pipeline = KnowledgePipeline(
        session_factory,
        _Runner(interrupt_attempt if interrupt else None, artifacts),
        PipelineCheckpointVerifier(store),
    )
    with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
        runner.run(pipeline.run(job_id))

    with engine.connect() as connection:
        job = connection.execute(
            text("SELECT stage,progress,terminal_at FROM knowledge_ingestion_jobs WHERE id=:id"),
            {"id": job_id},
        ).one()
        document = connection.execute(
            text("SELECT current_version_id,state FROM knowledge_documents WHERE id=:id"),
            {"id": document_id},
        ).one()
        versions = dict(
            connection.execute(
                text(
                    "SELECT id,publish_state FROM knowledge_document_versions WHERE document_id=:id"
                ),
                {"id": document_id},
            ).all()
        )
    engine.dispose()
    if interrupt:
        assert document.current_version_id == old_version_id
        assert versions == {old_version_id: "published", new_version_id: "pending"}
        assert job.stage == ("canceled" if interrupt == "cancel" else "coverage_verified")
        return
    assert job.stage == "published" and job.progress == 100 and job.terminal_at is not None
    assert document.current_version_id == new_version_id and document.state == "active"
    assert versions == {old_version_id: "superseded", new_version_id: "published"}


class _SelfPersistingStageRunner:
    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    async def advance(self, job):
        if job.stage == IngestionStage.SOURCE_PREPARED:
            async with self.session_factory.begin() as session:
                await session.execute(
                    text(
                        "UPDATE knowledge_ingestion_jobs "
                        "SET stage='artifacts_saved', progress=60 "
                        "WHERE id=:id AND stage='source_prepared'"
                    ),
                    {"id": job.id},
                )
            return PipelineAdvance(
                next_stage=IngestionStage.ARTIFACTS_SAVED,
                progress=60,
                checkpoint=IngestionCheckpoint(
                    stage=IngestionStage.ARTIFACTS_SAVED,
                    counts={"artifactCount": 2},
                ),
            )
        raise PipelineStageFailure(KnowledgeErrorCategory.MINERU_UNAVAILABLE, retryable=True)


def test_pipeline_accepts_verified_stage_that_persisted_its_own_target_state(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    engine = create_engine(postgres_url)
    base_id, document_id, version_id, job_id = (uuid4() for _ in range(4))
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM knowledge_deletion_jobs"))
        connection.execute(text("DELETE FROM knowledge_ingestion_jobs"))
        connection.execute(text("UPDATE knowledge_documents SET current_version_id = NULL"))
        connection.execute(text("DELETE FROM knowledge_document_versions"))
        connection.execute(text("DELETE FROM knowledge_documents"))
        connection.execute(text("DELETE FROM knowledge_bases"))
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name,state) VALUES (:id,'Base','active')"),
            {"id": base_id},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_documents "
                "(id,knowledge_base_id,source_kind,source_identity_sha256,display_name,state) "
                "VALUES (:id,:base,'local_file',:sha,'beam.pdf','processing')"
            ),
            {"id": document_id, "base": base_id, "sha": "a" * 64},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_document_versions "
                "(id,document_id,version_number,source_sha256,content_fingerprint_sha256,"
                "source_mime_type,source_size_bytes,mineru_model,mineru_output_version,"
                "artifact_manifest_sha256,publish_state) "
                "VALUES (:id,:document,1,:sha,:sha,'application/pdf',4,'vlm','v1',:sha,'pending')"
            ),
            {"id": version_id, "document": document_id, "sha": "b" * 64},
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_ingestion_jobs "
                "(id,knowledge_base_id,document_id,version_id,source_kind,idempotency_key,"
                "display_name,stage,progress,attempt) "
                "VALUES (:id,:base,:document,:version,'local_file',:key,'beam.pdf',"
                "'source_prepared',20,1)"
            ),
            {
                "id": job_id,
                "base": base_id,
                "document": document_id,
                "version": version_id,
                "key": uuid4(),
            },
        )

    session_factory = create_session_factory(_settings(postgres_url, tmp_path))
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    pipeline = KnowledgePipeline(
        session_factory,
        _SelfPersistingStageRunner(session_factory),
        PipelineCheckpointVerifier(store),
    )
    with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
        runner.run(pipeline.run(job_id))

    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT stage,progress,checkpoint_json FROM knowledge_ingestion_jobs WHERE id=:id"
            ),
            {"id": job_id},
        ).one()
    engine.dispose()
    assert row.stage == "retryable_failed"
    assert row.progress == 60
    assert row.checkpoint_json["resumeStage"] == "artifacts_saved"
    assert row.checkpoint_json["pipelineStages"]["artifacts_saved"]["counts"] == {
        "artifactCount": 2
    }
