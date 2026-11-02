from __future__ import annotations

import io
import json
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest
from alembic import command
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from src.infrastructure.app_factory import create_app
from src.modules.knowledge.ingestion.sources import pdf_segments
from src.modules.knowledge.provider_policy import MINERU_POLICY
from tests.integration.knowledge.test_knowledge_catalog_api import (
    HEADERS,
    _clear,
    _config,
    _settings,
)
from tests.integration.knowledge.test_local_file_ingestion_api import (
    TAURI_HEADERS,
    _data_dir,
    _request,
)


def _many_page_pdf(path: Path, page_count: int) -> Path:
    writer = PdfWriter()
    for _ in range(page_count):
        writer.add_blank_page(width=10, height=10)
    with path.open("wb") as target:
        writer.write(target)
    return path


def _docx_bytes() -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<document/>")
    return output.getvalue()


def test_cancel_is_idempotent_and_retry_invalidates_generation(
    postgres_url: str, tmp_path: Path
) -> None:
    from uuid import uuid4

    from sqlalchemy import create_engine, text

    command.upgrade(_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, _data_dir(tmp_path)))
    source = _many_page_pdf(tmp_path / "cancel.pdf", 1)
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Cancel"}
        ).json()
        job = client.post(
            f"/api/internal/v1/knowledge-bases/{base['id']}/ingestions",
            headers=TAURI_HEADERS,
            json=_request(source),
        ).json()[0]
        headers = {**HEADERS, "Idempotency-Key": str(uuid4())}
        path = f"/api/v1/knowledge-ingestions/{job['id']}/cancel"
        response = client.post(path, headers=headers, json={})
        assert response.status_code == 200 and response.json()["stage"] == "canceled"
        assert client.post(path, headers=headers, json={}).json() == response.json()
        engine = create_engine(postgres_url)
        with engine.connect() as connection:
            generation = connection.execute(
                text("SELECT generation FROM knowledge_ingestion_jobs WHERE id=:id"),
                {"id": job["id"]},
            ).scalar_one()
        import asyncio

        from src.infrastructure.app_factory import uvicorn_selector_event_loop_factory
        from src.infrastructure.database.session import create_session_factory
        from src.modules.knowledge.artifacts.store import ArtifactStore
        from src.modules.knowledge.ingestion.stages.parse import MinerUParseStage, MinerUStageError

        stage = MinerUParseStage(
            create_session_factory(_settings(postgres_url, tmp_path / "data")),
            ArtifactStore(tmp_path / "data" / "knowledge", max_source_bytes=1024),
            None,
        )
        with (
            asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner,
            pytest.raises(MinerUStageError),
        ):
            runner.run(stage._persist_processing(job["id"], 60))
        response = client.post(
            f"/api/v1/knowledge-ingestions/{job['id']}/retry", headers=headers, json={}
        )
        assert response.status_code == 200
        assert (
            client.post(
                f"/api/v1/knowledge-ingestions/{job['id']}/retry", headers=headers, json={}
            ).json()
            == response.json()
        )
        with engine.connect() as connection:
            new_generation = connection.execute(
                text("SELECT generation FROM knowledge_ingestion_jobs WHERE id=:id"),
                {"id": job["id"]},
            ).scalar_one()
        assert generation != new_generation
        with (
            asyncio.Runner(loop_factory=uvicorn_selector_event_loop_factory) as runner,
            pytest.raises(MinerUStageError),
        ):
            runner.run(stage._persist_processing(job["id"], 60, generation))
        engine.dispose()


def test_six_segments_start_without_confirmation(postgres_url: str, tmp_path: Path) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    source = _many_page_pdf(tmp_path / "large.pdf", 1_001)
    app = create_app(_settings(postgres_url, _data_dir(tmp_path)))
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Large"}
        ).json()
        accepted = client.post(
            f"/api/internal/v1/knowledge-bases/{base['id']}/ingestions",
            headers=TAURI_HEADERS,
            json=_request(source),
        )
        assert accepted.status_code == 200
        job = accepted.json()[0]
        assert job["stage"] == "source_prepared"
        assert job["segmentCount"] == 6
        assert "confirmationRequired" not in job
        assert (
            client.post(
                f"/api/v1/knowledge-ingestions/{job['id']}/confirm", headers=HEADERS, json={}
            ).status_code
            == 404
        )

        detail = client.get(
            f"/api/v1/knowledge-bases/{base['id']}/documents/{job['documentId']}",
            headers=HEADERS,
        ).json()
        assert detail["versions"][0]["segmented"] is True
        assert detail["versions"][0]["segmentCount"] == 6
        version_id = detail["versions"][0]["id"]
        artifact_root = (
            tmp_path
            / "data"
            / "knowledge"
            / "artifacts"
            / base["id"]
            / job["documentId"]
            / version_id
        )
        segment_manifest = json.loads(
            (artifact_root / "derived" / "source-segments.json").read_text(encoding="utf-8")
        )
        assert len(segment_manifest["segments"]) == 6
        core_pages = [
            mapping["originalPageIndex"]
            for segment in segment_manifest["segments"]
            for mapping in segment["pageMap"]
            if mapping["coreOwner"]
        ]
        assert core_pages == list(range(1_001))
        assert len(list((artifact_root / "derived" / "segments").glob("*.pdf"))) == 6
        assert not (tmp_path / "data" / "knowledge" / "staging" / job["id"]).exists()


def test_small_pdf_is_prepared_without_confirmation(postgres_url: str, tmp_path: Path) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    source = _many_page_pdf(tmp_path / "small.pdf", 2)
    app = create_app(_settings(postgres_url, _data_dir(tmp_path)))
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Small"}
        ).json()
        job = client.post(
            f"/api/internal/v1/knowledge-bases/{base['id']}/ingestions",
            headers=TAURI_HEADERS,
            json=_request(source),
        ).json()[0]
        assert job["stage"] == "source_prepared"
        assert job["segmentCount"] == 1
        assert "confirmationRequired" not in job
        detail = client.get(
            f"/api/v1/knowledge-bases/{base['id']}/documents/{job['documentId']}",
            headers=HEADERS,
        ).json()
        version_id = detail["versions"][0]["id"]
        full_segment_manifest = json.loads(
            (
                tmp_path
                / "data"
                / "knowledge"
                / "artifacts"
                / base["id"]
                / job["documentId"]
                / version_id
                / "derived"
                / "source-segments.json"
            ).read_text(encoding="utf-8")
        )
        assert len(full_segment_manifest["segments"]) == 1
        assert full_segment_manifest["segments"][0]["kind"] == "full"
        assert full_segment_manifest["segments"][0]["corePageStart"] == 0
        assert full_segment_manifest["segments"][0]["corePageEnd"] == 1
        assert (
            client.post(
                f"/api/v1/knowledge-ingestions/{job['id']}/confirm",
                headers=HEADERS,
                json={},
            ).status_code
            == 404
        )


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("oversized.docx", _docx_bytes()),
        ("oversized.png", b"\x89PNG\r\n\x1a\nimage-content"),
    ],
)
def test_oversized_non_pdf_requires_pdf_without_creating_segments(
    postgres_url: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
    content: bytes,
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    monkeypatch.setattr(
        pdf_segments,
        "MINERU_POLICY",
        replace(MINERU_POLICY, max_submission_bytes=8),
    )
    source = tmp_path / filename
    source.write_bytes(content)
    app = create_app(_settings(postgres_url, _data_dir(tmp_path)))
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": filename}
        ).json()
        job = client.post(
            f"/api/internal/v1/knowledge-bases/{base['id']}/ingestions",
            headers=TAURI_HEADERS,
            json=_request(source),
        ).json()[0]
        assert job["stage"] == "action_required"
        assert job["errorCategory"] == "oversize_requires_pdf"
        detail = client.get(
            f"/api/v1/knowledge-bases/{base['id']}/documents/{job['documentId']}",
            headers=HEADERS,
        ).json()
        version_id = detail["versions"][0]["id"]
        segments = (
            tmp_path
            / "data"
            / "knowledge"
            / "artifacts"
            / base["id"]
            / job["documentId"]
            / version_id
            / "derived"
            / "segments"
        )
        assert not segments.exists()
