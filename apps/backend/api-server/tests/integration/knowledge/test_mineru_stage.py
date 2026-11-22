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
from src.modules.knowledge.ingestion.pipeline import _pipeline_job
from src.modules.knowledge.ingestion.stages.parse import MinerUParseStage, MinerUStageError
from src.modules.knowledge.integrations.mineru import (
    MinerUArtifactSet,
    MinerUProviderError,
    MinerUState,
    MinerUStatus,
    MinerUSubmission,
    SourceSegmentInput,
)
from src.modules.knowledge.models import KnowledgeIngestionJob
from src.modules.knowledge.representation.mineru import MinerUSourceLoader
from tests.integration.knowledge.test_knowledge_catalog_api import (
    HEADERS,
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
        return MinerUSubmission(segment.data_id, "batch-safe")

    async def poll(self, submission: MinerUSubmission) -> MinerUStatus:
        del submission
        self.poll_count += 1
        if self.poll_count == 1:
            return MinerUStatus(MinerUState.PROCESSING, 40)
        return MinerUStatus(MinerUState.SUCCEEDED, 100)

    async def save_all(
        self, submission: MinerUSubmission, destination: Path, *, status: MinerUStatus | None = None
    ) -> MinerUArtifactSet:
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


class RetryableVlm(FakeMinerU):
    def __init__(self) -> None:
        super().__init__()
        self.submissions: list[SourceSegmentInput] = []

    async def submit_file(self, segment: SourceSegmentInput) -> MinerUSubmission:
        self.submissions.append(segment)
        self.submit_count += 1
        return MinerUSubmission(segment.data_id, f"batch-{segment.model}")

    async def poll(self, submission: MinerUSubmission) -> MinerUStatus:
        self.poll_count += 1
        if submission.batch_id == "batch-vlm":
            raise MinerUProviderError(KnowledgeErrorCategory.MINERU_UNAVAILABLE, resubmit=True)
        return MinerUStatus(MinerUState.SUCCEEDED, 100)


def _pdf(path: Path) -> Path:
    writer = PdfWriter()
    writer.add_blank_page(width=10, height=10)
    with path.open("wb") as target:
        writer.write(target)
    return path


@pytest.mark.parametrize("fallback", [False, True])
def test_parse_stage_persists_resume_and_every_archive_member(
    postgres_url: str, tmp_path: Path, fallback: bool
) -> None:
    command.upgrade(_config(postgres_url), "head")
    source = _pdf(tmp_path / "source.pdf")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Parsed"}
        ).json()
        job = client.post(
            f"/api/internal/v1/knowledge-bases/{base['id']}/document-intakes",
            headers=TAURI_HEADERS,
            json={
                "idempotencyKey": str(uuid4()),
                "files": [{"ordinal": 0, "selectedPath": str(source)}],
            },
        ).json()[0]

    mineru = RetryableVlm() if fallback else FakeMinerU()

    async def run_stage_twice():
        session_factory = create_session_factory(_settings(postgres_url, tmp_path))
        store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=2_147_483_648)
        stage = MinerUParseStage(
            session_factory,
            store,
            mineru,
            max_polls=3,
            poll_interval_seconds=0,
        )
        try:
            async with session_factory() as session:
                row = await session.get(KnowledgeIngestionJob, UUID(job["id"]))
                assert row is not None
                prepared = _pipeline_job(row)
            segments = MinerUSourceLoader(store).load_files(prepared)
            result = await stage.run_files(
                prepared.id, prepared.ids, segments, generation=prepared.generation
            )
            restored = await stage.resume(
                prepared.id, prepared.ids, segments=segments, generation=prepared.generation
            )
            retained = next(
                record
                for record in restored.records
                if record.relative_path.name == "future-provider-file.bin"
            )
            with store.open_verified(store.reference(prepared.ids, retained)) as stream:
                assert stream.read() == b"unknown but retained"
            return result, restored, segments[0].data_id
        finally:
            await session_factory.kw["bind"].dispose()

    result, restored, data_id = asyncio.run(run_stage_twice())
    assert len(result.manifest_sha256) == 64
    assert mineru.submit_count == (2 if fallback else 1)
    assert mineru.poll_count == 2 and mineru.save_count == 1
    assert restored.manifest_sha256 == result.manifest_sha256
    if isinstance(mineru, RetryableVlm):
        assert [(item.model, item.data_id) for item in mineru.submissions] == [
            ("vlm", data_id),
            ("pipeline", data_id),
        ]

    engine = create_engine(postgres_url)
    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT stage, progress, provider_request_ids_json, provider_models_json, checkpoint_json "
                "FROM knowledge_ingestion_jobs WHERE id=:id"
            ),
            {"id": job["id"]},
        ).one()
    engine.dispose()
    assert row.stage == "artifacts_saved" and row.progress == 60
    assert row.provider_request_ids_json["mineru"][data_id] == {
        "batchId": "batch-pipeline" if fallback else "batch-safe",
        "dataId": data_id,
        "kind": "batch",
    }
    assert row.provider_models_json["mineru_segment_routes"][data_id] == (
        "pipeline" if fallback else "vlm"
    )
    assert row.checkpoint_json["mineruArtifactManifestSha256"] == result.manifest_sha256


def test_parse_stage_does_not_submit_canceled_job(postgres_url: str, tmp_path: Path) -> None:
    command.upgrade(_config(postgres_url), "head")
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
                "(id,knowledge_base_id,source_kind,idempotency_key,display_name,stage,progress,attempt) "
                "VALUES (:id,:base,'local_file',gen_random_uuid(),'large.pdf','canceled',15,1)"
            ),
            {"id": job_id, "base": base_id},
        )

    async def reject_canceled() -> None:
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
        asyncio.run(reject_canceled())
    assert raised.value.category is KnowledgeErrorCategory.MINERU_PARSE_FAILED
    assert mineru.submit_count == 0


def test_retryable_mineru_failure_persists_the_exact_resume_stage(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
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
                "progress,attempt) VALUES "
                "(:id,:base,'local_file',gen_random_uuid(),'retry.pdf',"
                "'mineru_processing',25,1)"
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
