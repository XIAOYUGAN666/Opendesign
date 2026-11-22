from __future__ import annotations

from pathlib import Path
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings

WORKSPACE_ROOT = Path(__file__).resolve().parents[3]
HEADERS = {"authorization": "Bearer public-token-for-integration-tests"}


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


class _Worker:
    def __init__(self) -> None:
        self.enqueued: list[UUID] = []

    async def start(self) -> None:
        return None

    async def recover_nonterminal(self) -> int:
        return 0

    async def enqueue(self, job_id: UUID) -> None:
        self.enqueued.append(job_id)

    async def stop(self) -> None:
        return None


def test_status_and_retry_restore_precise_checkpoint_and_enqueue_once(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    engine = create_engine(postgres_url)
    worker = _Worker()
    app = create_app(_settings(postgres_url, tmp_path), knowledge_worker=worker)
    from tests.integration.knowledge.test_default_ingestion_pipeline import _pdf
    from tests.integration.knowledge.test_local_file_ingestion_api import TAURI_HEADERS

    with TestClient(app) as client:
        base_id = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Base"}
        ).json()["id"]
        source = _pdf(tmp_path / "beam.pdf")
        accepted = client.post(
            f"/api/internal/v1/knowledge-bases/{base_id}/document-intakes",
            headers=TAURI_HEADERS,
            json={
                "idempotencyKey": str(uuid4()),
                "files": [{"ordinal": 0, "selectedPath": str(source)}],
            },
        ).json()[0]
        job_id, document_id = UUID(accepted["id"]), UUID(accepted["documentId"])
        assert accepted["stage"] == "source_prepared"
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE knowledge_ingestion_jobs SET stage='retryable_failed', progress=20, "
                    "safe_error_category='qdrant_unavailable', "
                    'checkpoint_json=checkpoint_json || \'{"resumeStage":"source_prepared"}\'::jsonb WHERE id=:id'
                ),
                {"id": job_id},
            )
        worker.enqueued.clear()
        recovered = client.get(f"/api/v1/knowledge-bases/{base_id}/ingestions", headers=HEADERS)
        assert recovered.status_code == 200
        assert recovered.json() == [
            {
                "id": str(job_id),
                "knowledgeBaseId": str(base_id),
                "documentId": str(document_id),
                "sourceKind": "local_file",
                "displayName": "beam.pdf",
                "stage": "retryable_failed",
                "progress": 20,
                "attempt": 1,
                "segmentCount": 1,
                "errorCategory": "qdrant_unavailable",
                "createdAt": recovered.json()[0]["createdAt"],
                "updatedAt": recovered.json()[0]["updatedAt"],
            }
        ]
        status = client.get(f"/api/v1/knowledge-ingestions/{job_id}", headers=HEADERS)
        assert status.status_code == 200
        assert status.json()["errorCategory"] == "qdrant_unavailable"
        retry_headers = {**HEADERS, "Idempotency-Key": str(uuid4())}
        retry = client.post(
            f"/api/v1/knowledge-ingestions/{job_id}/retry", headers=retry_headers, json={}
        )
        assert retry.status_code == 200
        assert retry.json()["stage"] == "source_prepared"
        assert retry.json()["attempt"] == 2
        assert retry.json()["errorCategory"] is None
        duplicate = client.post(
            f"/api/v1/knowledge-ingestions/{job_id}/retry", headers=retry_headers, json={}
        )
        assert duplicate.json() == retry.json()
        assert (
            client.post(
                f"/api/v1/knowledge-ingestions/{job_id}/retry",
                headers={**HEADERS, "Idempotency-Key": str(uuid4())},
                json={},
            ).status_code
            == 409
        )
    assert worker.enqueued == [job_id]

    engine.dispose()
