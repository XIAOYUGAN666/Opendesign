from __future__ import annotations

import asyncio
import zipfile
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import create_app
from src.infrastructure.database.session import create_session_factory
from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.ingestion.sources.url import PublicWebPageSource
from src.modules.knowledge.ingestion.stages.parse import MinerUParseStage, MinerUStageError
from src.modules.knowledge.integrations.mineru import (
    MinerUArtifactSet,
    MinerUState,
    MinerUStatus,
    MinerUSubmission,
    SourceSegmentInput,
)
from tests.integration.knowledge.test_knowledge_catalog_api import (
    HEADERS,
    _clear,
    _config,
    _settings,
)
from tests.integration.knowledge.test_local_file_ingestion_api import TAURI_HEADERS


@dataclass
class FakeMinerU:
    submit_count: int = 0
    poll_count: int = 0
    save_count: int = 0

    async def submit_file(self, segment: SourceSegmentInput) -> MinerUSubmission:
        self.submit_count += 1
        return MinerUSubmission("batch", segment.data_id, batch_id="batch-safe")

    async def submit_webpage(self, source: PublicWebPageSource) -> MinerUSubmission:
        self.submit_count += 1
        return MinerUSubmission("url", source.identity_sha256[:32], task_id="task-safe")

    async def poll(self, submission: MinerUSubmission) -> MinerUStatus:
        del submission
        self.poll_count += 1
        if self.poll_count == 1:
            return MinerUStatus(MinerUState.PROCESSING, 40)
        return MinerUStatus(MinerUState.SUCCEEDED, 100)

    async def save_all(self, submission: MinerUSubmission, destination: Path) -> MinerUArtifactSet:
        del submission
        self.save_count += 1
        destination.mkdir(parents=True)
        archive = destination / "raw-result.zip"
        with zipfile.ZipFile(archive, "w") as output:
            output.writestr("document.md", "parsed content")
            output.writestr(
                "document_content_list.json",
                '[{"type":"image","img_path":"assets/image.png"}]',
            )
            output.writestr("assets/image.png", b"synthetic image bytes")
            output.writestr("future-provider-file.bin", b"unknown but retained")
        return MinerUArtifactSet(archive)


def _pdf(path: Path) -> Path:
    writer = PdfWriter()
    writer.add_blank_page(width=10, height=10)
    with path.open("wb") as target:
        writer.write(target)
    return path


def test_parse_stage_persists_resume_and_every_archive_member(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    source = _pdf(tmp_path / "source.pdf")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Parsed"}
        ).json()
        job = client.post(
            f"/api/internal/v1/knowledge-bases/{base['id']}/ingestions",
            headers=TAURI_HEADERS,
            json={
                "idempotencyKey": str(uuid4()),
                "files": [{"ordinal": 0, "selectedPath": str(source)}],
            },
        ).json()[0]

    engine = create_engine(postgres_url)
    with engine.connect() as connection:
        version_id = connection.execute(
            text("SELECT version_id FROM knowledge_ingestion_jobs WHERE id=:id"),
            {"id": job["id"]},
        ).scalar_one()
    engine.dispose()
    ids = ArtifactIds(UUID(base["id"]), UUID(job["documentId"]), version_id)
    segment_path = next((tmp_path / "knowledge" / "artifacts").rglob("derived/segments/*.pdf"))
    mineru = FakeMinerU()

    async def run_stage_twice():
        session_factory = create_session_factory(_settings(postgres_url, tmp_path))
        stage = MinerUParseStage(
            session_factory,
            ArtifactStore(tmp_path / "knowledge", max_source_bytes=2_147_483_648),
            mineru,
            max_polls=3,
            poll_interval_seconds=0,
        )
        try:
            result = await stage.run_files(
                UUID(job["id"]),
                ids,
                (SourceSegmentInput(segment_path, "segment-safe"),),
            )
            restored = await stage.resume(UUID(job["id"]), ids)
            return result, restored
        finally:
            await session_factory.kw["bind"].dispose()

    result, restored = asyncio.run(run_stage_twice())
    assert len(result.manifest_sha256) == 64
    assert mineru.submit_count == 1 and mineru.poll_count == 2 and mineru.save_count == 1
    assert list((tmp_path / "knowledge" / "artifacts").rglob("future-provider-file.bin"))

    assert restored.manifest_sha256 == result.manifest_sha256
    assert mineru.submit_count == 1 and mineru.save_count == 1

    engine = create_engine(postgres_url)
    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT stage, progress, provider_request_ids_json, checkpoint_json "
                "FROM knowledge_ingestion_jobs WHERE id=:id"
            ),
            {"id": job["id"]},
        ).one()
    engine.dispose()
    assert row.stage == "artifacts_saved" and row.progress == 60
    assert row.provider_request_ids_json["mineru"]["segment-safe"] == {
        "batchId": "batch-safe",
        "dataId": "segment-safe",
        "kind": "batch",
    }
    assert row.checkpoint_json["mineruArtifactManifestSha256"] == result.manifest_sha256


def test_parse_stage_does_not_submit_before_confirmation(postgres_url: str, tmp_path: Path) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    create_app(_settings(postgres_url, tmp_path))
    mineru = FakeMinerU()
    job_id = uuid4()
    with create_engine(postgres_url).begin() as connection:
        base_id = connection.execute(
            text(
                "INSERT INTO knowledge_bases (id,name,sort_order,state) "
                "VALUES (gen_random_uuid(),'Confirm',0,'active') RETURNING id"
            )
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO knowledge_ingestion_jobs "
                "(id,knowledge_base_id,source_kind,idempotency_key,display_name,stage,progress,attempt,confirmation_required) "
                "VALUES (:id,:base,'local_file',gen_random_uuid(),'large.pdf','awaiting_confirmation',15,1,true)"
            ),
            {"id": job_id, "base": base_id},
        )

    async def reject_unconfirmed() -> None:
        session_factory = create_session_factory(_settings(postgres_url, tmp_path))
        stage = MinerUParseStage(
            session_factory,
            ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024),
            mineru,
        )
        try:
            await stage.run_files(
                job_id,
                ArtifactIds(base_id, uuid4(), uuid4()),
                (SourceSegmentInput(tmp_path / "never-opened.pdf", "segment"),),
            )
        finally:
            await session_factory.kw["bind"].dispose()

    with pytest.raises(MinerUStageError) as raised:
        asyncio.run(reject_unconfirmed())
    assert raised.value.category is KnowledgeErrorCategory.MINERU_PARSE_FAILED
    assert mineru.submit_count == 0


def test_retryable_mineru_failure_persists_the_exact_resume_stage(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    job_id = uuid4()
    with create_engine(postgres_url).begin() as connection:
        base_id = connection.execute(
            text(
                "INSERT INTO knowledge_bases (id,name,sort_order,state) "
                "VALUES (gen_random_uuid(),'Retry',0,'active') RETURNING id"
            )
        ).scalar_one()
        connection.execute(
            text(
                "INSERT INTO knowledge_ingestion_jobs "
                "(id,knowledge_base_id,source_kind,idempotency_key,display_name,stage,"
                "progress,attempt,confirmation_required) VALUES "
                "(:id,:base,'local_file',gen_random_uuid(),'retry.pdf',"
                "'mineru_processing',25,1,false)"
            ),
            {"id": job_id, "base": base_id},
        )

    async def persist_failure() -> None:
        session_factory = create_session_factory(_settings(postgres_url, tmp_path))
        stage = MinerUParseStage(
            session_factory,
            ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024),
            FakeMinerU(),
        )
        try:
            await stage._persist_failure(job_id, KnowledgeErrorCategory.MINERU_UNAVAILABLE)
        finally:
            await session_factory.kw["bind"].dispose()

    asyncio.run(persist_failure())
    with create_engine(postgres_url).connect() as connection:
        row = connection.execute(
            text("SELECT stage, checkpoint_json FROM knowledge_ingestion_jobs WHERE id=:id"),
            {"id": job_id},
        ).one()
    assert row.stage == "retryable_failed"
    assert row.checkpoint_json["resumeStage"] == "mineru_processing"
