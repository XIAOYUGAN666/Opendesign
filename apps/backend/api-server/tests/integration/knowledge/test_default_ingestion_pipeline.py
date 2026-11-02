from __future__ import annotations

import asyncio
import time
import zipfile
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import create_app, uvicorn_selector_event_loop_factory
from src.infrastructure.database.session import create_session_factory
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.composition import (
    DenseEmbedding,
    KnowledgeIntegrations,
    SparseEmbedding,
)
from src.modules.knowledge.enums import IngestionStage
from src.modules.knowledge.ingestion.pipeline import KnowledgePipeline, compose_knowledge_worker
from src.modules.knowledge.integrations.mineru import (
    MinerUArtifactSet,
    MinerUState,
    MinerUStatus,
    MinerUSubmission,
)
from src.modules.knowledge.integrations.qdrant import PointVerification
from src.modules.knowledge.schemas import LocalFileIngestionRequest, LocalFileSelection
from src.modules.knowledge.service import KnowledgeService
from tests.integration.knowledge.test_knowledge_catalog_api import _clear, _config, _settings

PUBLIC_HEADERS = {"authorization": "Bearer public-token-for-integration-tests"}
TAURI_HEADERS = {"authorization": "Bearer tauri-token-for-integration-tests"}


class _SuccessfulMinerU:
    async def submit_file(self, segment):
        return MinerUSubmission("batch", segment.data_id, batch_id="batch")

    async def submit_webpage(self, source):
        raise AssertionError("webpage submission is outside this test")

    async def poll(self, submission):
        return MinerUStatus(MinerUState.SUCCEEDED, 100)

    async def save_all(self, submission, destination):
        destination.mkdir(parents=True)
        archive = destination / "result.zip"
        with zipfile.ZipFile(archive, "w") as target:
            target.writestr("document.md", "# Beam\n\nVerified engineering content")
            target.writestr(
                "document_content_list.json",
                '[{"type":"text","page_idx":0,"text":"Verified engineering content"}]',
            )
        return MinerUArtifactSet(archive)


class _TextEmbeddings:
    async def embed_documents(self, inputs):
        return tuple(
            DenseEmbedding(
                attribution_id=item.attribution_id,
                model="text-embedding-3-small",
                dimensions=1536,
                input_sha256=item.input_sha256,
                values=(1.0,) + (0.0,) * 1535,
            )
            for item in inputs
        )


class _SparseEmbeddings:
    async def embed_documents(self, inputs):
        return tuple(
            SparseEmbedding(
                model="Qdrant/bm25",
                tokenizer_version="test",
                input_sha256="0" * 64,
                indices=(1,),
                values=(1.0,),
            )
            for _ in inputs
        )


class _MultimodalEmbeddings:
    async def embed_assets(self, inputs):
        assert inputs == ()
        return ()


class _VerifiedVectorStore:
    def __init__(self) -> None:
        self.points = ()

    async def ensure_schema(self):
        return None

    async def upsert_points(self, knowledge_base_id, points):
        assert all(point.payload.knowledge_base_id == knowledge_base_id for point in points)
        by_id = {point.point_id: point for point in self.points}
        by_id.update({point.point_id: point for point in points})
        self.points = tuple(by_id.values())

    async def count_version(self, base_id, document_id, version_id):
        return sum(
            point.payload.knowledge_base_id == base_id
            and point.payload.document_id == document_id
            and point.payload.version_id == version_id
            for point in self.points
        )

    async def delete_version(self, base_id, document_id, version_id):
        self.points = tuple(
            point
            for point in self.points
            if not (
                point.payload.knowledge_base_id == base_id
                and point.payload.document_id == document_id
                and point.payload.version_id == version_id
            )
        )

    async def verify_points(self, knowledge_base_id, point_ids):
        selected = tuple(point for point in self.points if point.point_id in point_ids)
        return PointVerification(
            verified_ids=tuple(point.point_id for point in selected),
            vector_names={point.point_id: frozenset(point.vectors) for point in selected},
            version_ids={point.point_id: point.payload.version_id for point in selected},
        )

    async def delete_document(self, knowledge_base_id, document_id):
        raise AssertionError("deletion is outside this test")

    async def delete_base(self, knowledge_base_id):
        raise AssertionError("deletion is outside this test")


def _integrations() -> KnowledgeIntegrations:
    return KnowledgeIntegrations(
        _SuccessfulMinerU(),
        _TextEmbeddings(),
        _SparseEmbeddings(),
        _MultimodalEmbeddings(),
        _VerifiedVectorStore(),
    )


def _pdf(path: Path) -> Path:
    writer = PdfWriter()
    writer.add_blank_page(width=10, height=10)
    with path.open("wb") as target:
        writer.write(target)
    return path


class _CrashAfterCommittedStage(KnowledgePipeline):
    def __init__(self, source: KnowledgePipeline, target: IngestionStage) -> None:
        super().__init__(source.session_factory, source.runner, source.checkpoint_verifier)
        self.target = target

    async def _persist_advance(self, current, advance):
        persisted = await super()._persist_advance(current, advance)
        if persisted.stage == self.target:
            raise asyncio.CancelledError
        return persisted


async def _resume_twice(pipeline: KnowledgePipeline, job_id: UUID) -> None:
    await asyncio.gather(pipeline.run(job_id), pipeline.run(job_id))


@pytest.mark.parametrize(
    "crash_stage",
    [
        IngestionStage.ARTIFACTS_SAVED,
        IngestionStage.NORMALIZED,
        IngestionStage.CHUNKED,
        IngestionStage.EMBEDDED,
        IngestionStage.QDRANT_STAGED,
        IngestionStage.COVERAGE_VERIFIED,
    ],
)
def test_composed_pipeline_publishes_from_verified_source_with_real_postgresql(
    postgres_url: str, tmp_path: Path, crash_stage: IngestionStage
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    settings = _settings(postgres_url, data_dir)
    source = _pdf(tmp_path / "beam.pdf")
    engine = create_engine(postgres_url)
    base_id = uuid4()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name,state) VALUES (:id,'Base','active')"),
            {"id": base_id},
        )

    session_factory = create_session_factory(settings)
    service = KnowledgeService(
        session_factory,
        data_dir / "knowledge",
        None,
        max_source_bytes=2_147_483_648,
    )
    with asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner:
        result = runner.run(
            service.accept_local_files(
                base_id,
                LocalFileIngestionRequest(
                    idempotency_key=uuid4(),
                    files=(LocalFileSelection(ordinal=0, selected_path=str(source)),),
                ),
            )
        )[0]
        worker = compose_knowledge_worker(
            session_factory,
            ArtifactStore(data_dir / "knowledge", max_source_bytes=2_147_483_648),
            _integrations(),
            concurrency=1,
        )
        crashing = _CrashAfterCommittedStage(worker.pipeline, crash_stage)
        with pytest.raises(asyncio.CancelledError):
            runner.run(crashing.run(UUID(str(result.id))))
        runner.run(_resume_twice(worker.pipeline, UUID(str(result.id))))

    with engine.connect() as connection:
        assert (
            connection.execute(text("SELECT count(*) FROM knowledge_chunk_versions")).scalar_one()
            > 0
        )
        row = connection.execute(
            text(
                "SELECT j.stage,v.publish_state,d.current_version_id,v.id AS version_id,"
                "v.mineru_model,v.mineru_output_version "
                "FROM knowledge_ingestion_jobs j "
                "JOIN knowledge_document_versions v ON v.id=j.version_id "
                "JOIN knowledge_documents d ON d.id=j.document_id "
                "WHERE j.id=:id"
            ),
            {"id": result.id},
        ).one()
    engine.dispose()
    assert row.stage == "published"
    assert row.publish_state == "published"
    assert row.current_version_id == row.version_id
    assert (row.mineru_model, row.mineru_output_version) == ("vlm", "api-v4")
    cache_dir = data_dir / "knowledge" / "staging" / str(result.id) / "embedding-batches"
    assert not list(cache_dir.glob("*.json"))


def test_server_owned_lifespan_worker_processes_new_intake(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    settings = _settings(postgres_url, data_dir).model_copy(
        update={
            "mineru_token": "configured",
            "openai_api_key": "configured",
            "openrouter_api_key": "configured",
        }
    )
    app = create_app(
        settings,
        knowledge_integration_factory=lambda _settings, _store: _integrations(),
    )
    source = _pdf(tmp_path / "beam.pdf")

    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=PUBLIC_HEADERS, json={"name": "Base"}
        ).json()
        accepted = client.post(
            f"/api/internal/v1/knowledge-bases/{base['id']}/ingestions",
            headers=TAURI_HEADERS,
            json={
                "idempotencyKey": str(uuid4()),
                "files": [{"ordinal": 0, "selectedPath": str(source)}],
            },
        ).json()[0]
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            status = client.get(
                f"/api/v1/knowledge-ingestions/{accepted['id']}",
                headers=PUBLIC_HEADERS,
            ).json()
            if status["stage"] == "published":
                break
            time.sleep(0.02)

    assert status["stage"] == "published"
