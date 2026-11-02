from __future__ import annotations

from pathlib import Path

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


def _clear(database_url: str) -> None:
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM knowledge_deletion_jobs"))
        connection.execute(text("DELETE FROM knowledge_ingestion_jobs"))
        connection.execute(text("UPDATE knowledge_documents SET current_version_id = NULL"))
        connection.execute(text("DELETE FROM knowledge_document_versions"))
        connection.execute(text("DELETE FROM knowledge_documents"))
        connection.execute(text("DELETE FROM knowledge_bases"))
    engine.dispose()


def test_catalog_order_uses_complete_set_and_current_revision(
    postgres_url: str, tmp_path: Path
) -> None:
    from uuid import uuid4

    command.upgrade(_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        for name in ("A", "B", "C"):
            assert (
                client.post(
                    "/api/v1/knowledge-bases", headers=HEADERS, json={"name": name}
                ).status_code
                == 201
            )
        response = client.get("/api/v1/knowledge-bases/order", headers=HEADERS)
        assert response.status_code == 200
        current = response.json()
        ids = list(reversed(current["baseIds"]))
        headers = {**HEADERS, "Idempotency-Key": str(uuid4())}
        response = client.put(
            "/api/v1/knowledge-bases/order",
            headers=headers,
            json={"baseIds": ids, "expectedOrderRevision": current["orderRevision"]},
        )
        assert response.status_code == 200 and response.json()["baseIds"] == ids
        assert (
            client.put(
                "/api/v1/knowledge-bases/order",
                headers=headers,
                json={
                    "baseIds": current["baseIds"],
                    "expectedOrderRevision": current["orderRevision"],
                },
            ).status_code
            == 409
        )
        assert (
            client.put(
                "/api/v1/knowledge-bases/order",
                headers=headers,
                json={
                    "baseIds": ids[:-1],
                    "expectedOrderRevision": response.json()["orderRevision"],
                },
            ).status_code
            == 409
        )


def test_catalog_create_order_detail_and_patch(postgres_url: str, tmp_path: Path) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        later = client.post(
            "/api/v1/knowledge-bases",
            headers=HEADERS,
            json={"name": "  Later  ", "description": "  Notes  "},
        )
        first = client.post("/api/v1/knowledge-bases", headers=HEADERS, json={"name": "First"})
        assert later.status_code == first.status_code == 201
        later_id = later.json()["id"]
        patch = client.patch(
            f"/api/v1/knowledge-bases/{later_id}",
            headers=HEADERS,
            json={"name": "Renamed", "description": None, "sortOrder": 4},
        )
        assert patch.status_code == 200
        assert patch.json()["name"] == "Renamed"
        assert patch.json()["description"] is None
        catalog = client.get("/api/v1/knowledge-bases", headers=HEADERS)
        assert [item["name"] for item in catalog.json()] == ["First", "Renamed"]
        detail = client.get(f"/api/v1/knowledge-bases/{later_id}", headers=HEADERS)
        assert detail.status_code == 200
        assert detail.json()["documents"] == []
        assert (
            client.get(
                f"/api/v1/knowledge-bases/{'0' * 8}-0000-0000-0000-000000000000", headers=HEADERS
            ).status_code
            == 404
        )


def test_document_and_version_reads_enforce_base_ownership(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        left = client.post("/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Left"}).json()
        right = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Right"}
        ).json()
    engine = create_engine(postgres_url)
    with engine.begin() as connection:
        row = connection.execute(
            text(
                "INSERT INTO knowledge_documents "
                "(id, knowledge_base_id, source_kind, source_identity_sha256, display_name, state) "
                "VALUES (gen_random_uuid(), :base_id, 'local_file', :sha, 'code.pdf', 'active') RETURNING id"
            ),
            {"base_id": left["id"], "sha": "a" * 64},
        )
        document_id = str(row.scalar_one())
        version_id = str(
            connection.execute(
                text(
                    "INSERT INTO knowledge_document_versions "
                    "(id, document_id, version_number, source_sha256, content_fingerprint_sha256, "
                    "source_mime_type, source_size_bytes, mineru_model, mineru_output_version, "
                    "artifact_manifest_sha256, publish_state, published_at) "
                    "VALUES (gen_random_uuid(), :document_id, 1, :sha, :sha, 'application/pdf', 4, "
                    "'vlm', 'v1', :sha, 'published', CURRENT_TIMESTAMP) RETURNING id"
                ),
                {"document_id": document_id, "sha": "b" * 64},
            ).scalar_one()
        )
        connection.execute(
            text(
                "UPDATE knowledge_documents SET current_version_id = :version_id WHERE id = :document_id"
            ),
            {"version_id": version_id, "document_id": document_id},
        )
    engine.dispose()
    with TestClient(app) as client:
        documents = client.get(f"/api/v1/knowledge-bases/{left['id']}/documents", headers=HEADERS)
        assert documents.status_code == 200
        assert documents.json()[0]["displayName"] == "code.pdf"
        detail = client.get(
            f"/api/v1/knowledge-bases/{left['id']}/documents/{document_id}", headers=HEADERS
        )
        assert detail.status_code == 200
        assert detail.json()["versions"][0]["versionNumber"] == 1
        versions = client.get(
            f"/api/v1/knowledge-bases/{left['id']}/documents/{document_id}/versions",
            headers=HEADERS,
        )
        assert versions.status_code == 200
        assert versions.json()[0]["id"] == version_id
        assert (
            client.get(
                f"/api/v1/knowledge-bases/{right['id']}/documents/{document_id}", headers=HEADERS
            ).status_code
            == 404
        )


def test_deleting_base_is_hidden_and_rejects_mutation(postgres_url: str, tmp_path: Path) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        item = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Deleting"}
        ).json()
    engine = create_engine(postgres_url)
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE knowledge_bases SET state = 'deleting' WHERE id = :id"),
            {"id": item["id"]},
        )
    engine.dispose()
    with TestClient(app) as client:
        assert client.get("/api/v1/knowledge-bases", headers=HEADERS).json() == []
        included = client.get("/api/v1/knowledge-bases?includeDeleting=true", headers=HEADERS)
        assert included.json()[0]["state"] == "deleting"
        mutation = client.patch(
            f"/api/v1/knowledge-bases/{item['id']}",
            headers=HEADERS,
            json={"name": "Forbidden"},
        )
        assert mutation.status_code == 409
        assert mutation.json()["error"]["category"] == "KNOWLEDGE_BASE_NOT_WRITABLE"
