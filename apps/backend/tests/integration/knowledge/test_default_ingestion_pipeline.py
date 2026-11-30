from __future__ import annotations

import asyncio
import hashlib
import json
import time
import zipfile
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import create_engine, text

from src.interfaces.api.app_factory import create_app
from src.modules.knowledge.composition import (
    EmbeddingBatch,
    KnowledgeIntegrations,
    ProviderObservation,
)
from src.modules.knowledge.enums import IngestionStage
from src.modules.knowledge.generation import GenerationCoordinator
from src.modules.knowledge.ingestion.pipeline import DefaultPipelineStageRunner
from src.modules.knowledge.integrations.mineru import (
    MinerUArtifactSet,
    MinerUState,
    MinerUStatus,
    MinerUSubmission,
)
from src.modules.knowledge.models import KnowledgeIngestionJob
from src.modules.knowledge.representation.types import IndexCoverage
from tests.compatibility.knowledge.fixtures import BODY_LINES, format_rows, make_format
from tests.integration.knowledge.test_knowledge_catalog_api import _config, _settings

PUBLIC_HEADERS = {"authorization": "Bearer public-token-for-integration-tests"}
TAURI_HEADERS = {"authorization": "Bearer tauri-token-for-integration-tests"}


class _SuccessfulMinerU:
    def __init__(self):
        self.submissions = 0
        self.saves = 0

    async def submit_file(self, segment):
        assert segment.model == "vlm"
        self.submissions += 1
        return MinerUSubmission(segment.data_id, "batch")

    async def poll(self, submission):
        return MinerUStatus(MinerUState.SUCCEEDED, 100)

    async def save_all(self, submission, destination, *, status=None):
        self.saves += 1
        destination.mkdir(parents=True)
        archive = destination / "result.zip"
        with zipfile.ZipFile(archive, "w") as target:
            target.writestr("document.md", "# Beam\n\nVerified engineering content")
            target.writestr(
                "document_content_list.json",
                '[{"type":"text","page_idx":0,"text":"Verified engineering content"}]',
            )
        return MinerUArtifactSet(archive)


class _Embeddings:
    def __init__(self):
        self.text_calls = 0
        self.visual_calls = 0

    async def embed_text(self, items, *, query, guard=None):
        assert not query
        if guard is not None:
            await guard()
        self.text_calls += 1
        return EmbeddingBatch(
            {item.id: (0.1,) * 2048 for item in items},
            {},
            (ProviderObservation("text-embedding-v4", 1),),
        )

    async def embed_visual(self, items, *, query, guard=None):
        assert not query
        if guard is not None:
            await guard()
        self.visual_calls += 1
        return EmbeddingBatch(
            {item.id: (0.1,) * 2560 for item in items},
            {},
            (ProviderObservation("qwen3-vl-embedding", 1),),
        )


class _VerifiedVectorStore:
    def __init__(self):
        self.points = {}

    async def ensure_generation(self, *, generation_id, profile):
        self.points.setdefault(generation_id, {})

    async def read_reusable_embeddings(self, manifest, *, generation_id):
        return None

    async def upsert_representations(self, manifest, embeddings, *, generation_id):
        self.points[generation_id].update(
            {
                u.representation_id: u
                for u in manifest.units
                if str(u.representation_id) in embeddings.vectors or u.searchable_text is not None
            }
        )
        return await self.verify_representations(manifest, embeddings, generation_id=generation_id)

    async def verify_representations(self, manifest, embeddings, *, generation_id):
        failures = dict(embeddings.failures)
        indexed = []
        for unit in manifest.units:
            key = str(unit.representation_id)
            if unit.representation_id not in self.points[generation_id]:
                failures[key] = "point_missing"
            elif key in embeddings.vectors:
                indexed.append(unit.representation_id)
        return IndexCoverage(
            generation_id=generation_id,
            canonical_revision_id=manifest.canonical_revision_id,
            expected_representation_ids=tuple(u.representation_id for u in manifest.units),
            indexed_representation_ids=tuple(indexed),
            failures=failures,
        )

    async def delete_document(self, base_id, document_id, *, generation_ids):
        for generation in generation_ids:
            self.points[generation] = {
                key: unit
                for key, unit in self.points.get(generation, {}).items()
                if (unit.content_reference.knowledge_base_id, unit.content_reference.document_id)
                != (base_id, document_id)
            }

    async def delete_base(self, base_id, *, generation_ids):
        for generation in generation_ids:
            self.points[generation] = {
                key: unit
                for key, unit in self.points.get(generation, {}).items()
                if unit.content_reference.knowledge_base_id != base_id
            }


def _integrations():
    return KnowledgeIntegrations(_SuccessfulMinerU(), _Embeddings(), _VerifiedVectorStore())


def _pdf(path: Path) -> Path:
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    with path.open("wb") as target:
        writer.write(target)
    return path


def _await_stage(client, job_id, expected, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/knowledge-ingestions/{job_id}", headers=PUBLIC_HEADERS)
        assert response.status_code == 200
        status = response.json()
        if status["stage"] == expected:
            return status
        assert status["stage"] != "terminal_failed", status
        time.sleep(0.01)
    raise AssertionError(f"durable job did not reach {expected}")


def _accept(client, source):
    response = client.post("/api/v1/knowledge-bases", headers=PUBLIC_HEADERS, json={"name": "Base"})
    assert response.status_code == 201
    base_id = response.json()["id"]
    response = client.post(
        f"/api/internal/v1/knowledge-bases/{base_id}/document-intakes",
        headers=TAURI_HEADERS,
        json={
            "idempotencyKey": str(uuid4()),
            "files": [{"ordinal": 0, "selectedPath": str(source)}],
        },
    )
    assert response.status_code == 200, response.json()
    return base_id, response.json()[0]


@pytest.mark.parametrize(
    ("extension", "location_kind"),
    [
        (".bmp", "image"),
        (".docx", "document"),
        (".pptx", "slide"),
        (".xlsx", "sheet"),
        (".html", "web"),
    ],
)
def test_native_family_upload_reaches_canonical_and_index(
    postgres_url, tmp_path, extension, location_kind
):
    command.upgrade(_config(postgres_url), "head")
    row = next(item for item in format_rows() if item["extension"] == extension)
    source = make_format(row, tmp_path)
    if extension == ".html":
        source.write_text(
            '<html><body><p id="span">Verified span</p></body></html>', encoding="utf-8"
        )
    original_sha = hashlib.sha256(source.read_bytes()).hexdigest()

    class FormatMinerU(_SuccessfulMinerU):
        async def submit_file(self, segment):
            assert segment.model == ("html" if extension == ".html" else "vlm")
            assert hashlib.sha256(segment.path.read_bytes()).hexdigest() == original_sha
            self.submissions += 1
            return MinerUSubmission(segment.data_id, "verified-format")

        async def save_all(self, submission, destination, *, status=None):
            destination.mkdir(parents=True)
            archive = destination / "result.zip"
            with zipfile.ZipFile(archive, "w") as target:
                target.writestr("full.md", "Verified format fixture")
                if extension == ".html":
                    target.writestr("main.html", "<p>Verified span</p>")
                    target.writestr(
                        "content_list.json",
                        json.dumps(
                            [
                                [
                                    {
                                        "type": "paragraph",
                                        "content": [{"c": "Verified span", "t": "text"}],
                                    }
                                ]
                            ]
                        ),
                    )
                else:
                    target.writestr(
                        "document_content_list.json",
                        json.dumps([{"type": "text", "page_idx": 0, "text": BODY_LINES[0]}]),
                    )
            return MinerUArtifactSet(archive)

    integrations = KnowledgeIntegrations(FormatMinerU(), _Embeddings(), _VerifiedVectorStore())
    with TestClient(
        create_app(_settings(postgres_url, tmp_path), knowledge_integrations=integrations)
    ) as client:
        _base, job = _accept(client, source)
        _await_stage(client, job["id"], "published")
    points = list(integrations.vector_store.points.values())[-1]
    assert points and integrations.mineru.submissions == 1
    assert any(unit.location.kind == location_kind for unit in points.values())
    assert not any(unit.location.kind == "page" for unit in points.values())
    if extension == ".html":
        assert any(
            unit.location.kind == "web" and unit.location.fragment == "span"
            for unit in points.values()
        )
    if extension == ".bmp":
        assert integrations.embeddings.visual_calls > 0


@pytest.mark.parametrize(
    "crash_stage",
    [
        IngestionStage.ARTIFACTS_SAVED,
        IngestionStage.NORMALIZED,
        IngestionStage.CHUNKED,
        "embedding_cached",
        IngestionStage.QDRANT_STAGED,
        "generation_ready",
    ],
)
def test_composed_pipeline_publishes_from_verified_source_with_real_postgresql(
    postgres_url, tmp_path, monkeypatch, crash_stage
):
    command.upgrade(_config(postgres_url), "head")
    data = tmp_path / "data"
    data.mkdir()
    settings = _settings(postgres_url, data)
    source = _pdf(tmp_path / "beam.pdf")
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    bundle = _integrations()
    crashed = False
    expected_stage = {"embedding_cached": "chunked", "generation_ready": "qdrant_staged"}.get(
        crash_stage, str(crash_stage)
    )
    if crash_stage == "embedding_cached":
        original_upsert = _VerifiedVectorStore.upsert_representations

        async def crash_after_cached(self, *args, **kwargs):
            nonlocal crashed
            if not crashed:
                crashed = True
                raise asyncio.CancelledError
            return await original_upsert(self, *args, **kwargs)

        monkeypatch.setattr(_VerifiedVectorStore, "upsert_representations", crash_after_cached)
    elif crash_stage == "generation_ready":
        original_ready = GenerationCoordinator.mark_ready

        async def crash_after_ready(self, *args, **kwargs):
            nonlocal crashed
            result = await original_ready(self, *args, **kwargs)
            if not crashed:
                crashed = True
                raise asyncio.CancelledError
            return result

        monkeypatch.setattr(GenerationCoordinator, "mark_ready", crash_after_ready)
    else:
        original_advance = DefaultPipelineStageRunner.advance

        async def crash_after_stage(self, job):
            nonlocal crashed
            await original_advance(self, job)
            async with self.sessions() as session:
                row = await session.get(KnowledgeIngestionJob, job.id)
                reached = row.stage == expected_stage
            if reached and not crashed:
                crashed = True
                raise asyncio.CancelledError

        monkeypatch.setattr(DefaultPipelineStageRunner, "advance", crash_after_stage)
    with TestClient(create_app(settings, knowledge_integrations=bundle)) as client:
        base, accepted = _accept(client, source)
        deadline = time.monotonic() + 20
        while not crashed and time.monotonic() < deadline:
            status = client.get(
                f"/api/v1/knowledge-ingestions/{accepted['id']}", headers=PUBLIC_HEADERS
            ).json()
            assert status["stage"] not in {"terminal_failed", "retryable_failed"}, status
            time.sleep(0.01)
        assert crashed
        _await_stage(client, accepted["id"], expected_stage)
    assert crashed
    with TestClient(create_app(settings, knowledge_integrations=bundle)) as client:
        _await_stage(client, accepted["id"], "published")
        response = client.get(
            f"/api/v1/knowledge-bases/{base}/documents/{accepted['documentId']}",
            headers=PUBLIC_HEADERS,
        )
        assert response.status_code == 200
        assert response.json()["currentVersionId"] is not None
    engine = create_engine(postgres_url)
    try:
        with engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT j.stage,j.provider_models_json,c.id,c.parser_version,s.sha256 "
                    "FROM knowledge_ingestion_jobs j JOIN knowledge_canonical_revisions c ON c.id=j.candidate_canonical_id "
                    "JOIN knowledge_source_revisions s ON s.id=c.source_revision_id WHERE j.id=:id"
                ),
                {"id": accepted["id"]},
            ).one()
            assert (
                connection.execute(
                    text("SELECT count(*) FROM knowledge_canonical_blocks")
                ).scalar_one()
                > 0
            )
            assert row.stage == "published"
            assert row.sha256 == source_hash
            assert row.parser_version == "mineru-cloud-v1"
            assert row.provider_models_json["mineru"] == "official-precision-api-v4"
    finally:
        engine.dispose()
    assert bundle.mineru.submissions == bundle.mineru.saves == 1
    assert bundle.embeddings.text_calls == bundle.embeddings.visual_calls == 1
    assert hashlib.sha256(source.read_bytes()).hexdigest() == source_hash
    cache = data / "knowledge" / "staging" / accepted["id"] / "embedding-batches"
    assert not list(cache.glob("*.json"))


def test_server_owned_lifespan_worker_processes_new_intake(postgres_url, tmp_path):
    command.upgrade(_config(postgres_url), "head")
    (tmp_path / "data").mkdir()
    settings = _settings(postgres_url, tmp_path / "data").model_copy(
        update={"mineru_token": "configured", "dashscope_api_key": "configured"}
    )
    bundle = _integrations()
    app = create_app(settings, knowledge_integration_factory=lambda _settings, _store: bundle)
    source = _pdf(tmp_path / "beam.pdf")
    with TestClient(app) as client:
        _, accepted = _accept(client, source)
        _await_stage(client, accepted["id"], "published")
        assert client.get("/ok").json()["capabilities"]["knowledgeIngestion"] == "ready"
    assert bundle.embeddings.text_calls > 0
    assert bundle.embeddings.visual_calls > 0
