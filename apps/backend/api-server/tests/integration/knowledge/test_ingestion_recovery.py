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
                "display_name,stage,progress,attempt,checkpoint_json,safe_error_category"
                ") VALUES (:id,:base,:document,:version,'local_file',"
                ":key,'beam.pdf','retryable_failed',80,1,CAST(:checkpoint AS jsonb),"
                "'qdrant_unavailable')"
            ),
            {
                "id": job_id,
                "base": base_id,
                "document": document_id,
                "version": version_id,
                "key": uuid4(),
                "checkpoint": '{"resumeStage":"embedded"}',
            },
        )
    engine.dispose()

    worker = _Worker()
    app = create_app(_settings(postgres_url, tmp_path), knowledge_worker=worker)
    with TestClient(app) as client:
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
                "progress": 80,
                "attempt": 1,
                "segmentCount": None,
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
        assert retry.json()["stage"] == "embedded"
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
