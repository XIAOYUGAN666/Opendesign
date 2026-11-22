from __future__ import annotations

import json
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from src.infrastructure.config.settings import Settings
from src.infrastructure.logging.configuration import SensitiveValueRedactingFilter

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
PUBLIC_TOKEN = "public-token-security-marker-771"
TAURI_TOKEN = "tauri-token-security-marker-992"
AGENT_TOKEN = "agent-token-security-marker-883"


def _migration_config(database_url: str) -> Config:
    config = Config(str(WORKSPACE_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def _settings(database_url: str, data_dir: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_url=database_url,
        api_server_public_token=PUBLIC_TOKEN,
        api_server_tauri_token=TAURI_TOKEN,
        api_server_agent_token=AGENT_TOKEN,
        api_server_data_dir=str(data_dir),
        api_server_allowed_origins="http://localhost:3000",
    )


def test_public_contract_does_not_leak_paths_tokens_or_database_configuration(
    postgres_url: str,
    tmp_path: Path,
) -> None:
    command.upgrade(_migration_config(postgres_url), "head")
    selected_path = tmp_path / "private-marker-9713" / "workspace"
    selected_path.mkdir(parents=True)
    app = create_app(_settings(postgres_url, tmp_path))

    with TestClient(app, raise_server_exceptions=False) as client:
        public_on_internal = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers={"authorization": f"Bearer {PUBLIC_TOKEN}"},
            json={"selectedPath": str(selected_path)},
        )
        malformed = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers={
                "authorization": f"Bearer {TAURI_TOKEN}",
                "content-type": "application/json",
            },
            content=f'{{"selectedPath":"{selected_path}"',
        )
        invalid = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers={"authorization": f"Bearer {TAURI_TOKEN}"},
            json={"selectedPath": str(selected_path), "token": PUBLIC_TOKEN},
        )
        created = client.post(
            "/api/internal/v1/workspace-folder-intents",
            headers={"authorization": f"Bearer {TAURI_TOKEN}"},
            json={"selectedPath": str(selected_path)},
        )
        wrong_host = client.get("/ok", headers={"host": "untrusted.example"})
        disallowed_origin = client.options(
            "/api/v1/workspaces",
            headers={
                "origin": "https://untrusted.example",
                "access-control-request-method": "GET",
            },
        )
        openapi = client.get("/openapi.json")

    assert public_on_internal.status_code == 403
    assert malformed.status_code == 422
    assert invalid.status_code == 422
    assert created.status_code == 201
    assert wrong_host.status_code == 400
    assert "access-control-allow-origin" not in disallowed_origin.headers
    assert openapi.status_code == 200

    schema = openapi.json()
    assert set(schema["paths"]) == {
        "/api/v1/attachments/policy",
        "/api/v1/attachments/{attachment_id}",
        "/api/v1/attachments/{attachment_id}/content",
        "/api/v1/attachments/{attachment_id}/seal",
        "/api/v1/knowledge-ingestion-policy",
        "/api/v1/knowledge-bases",
        "/api/v1/knowledge-bases/{knowledge_base_id}",
        "/api/v1/knowledge-bases/{knowledge_base_id}/ingestions",
        "/api/v1/knowledge-bases/{knowledge_base_id}/documents",
        "/api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}",
        "/api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}/versions",
        "/api/v1/knowledge-bases/{knowledge_base_id}/url-ingestions",
        "/api/v1/knowledge-ingestions/{job_id}",
        "/api/v1/knowledge-ingestions/{job_id}/cancel",
        "/api/v1/knowledge-bases/order",
        "/api/v1/knowledge-bases/{base_id}/artifacts",
        "/api/v1/knowledge-bases/{base_id}/artifacts/diff",
        "/api/v1/knowledge-bases/{base_id}/artifacts/{version_id}",
        "/api/v1/knowledge-bases/{base_id}/artifacts/{version_id}/wiki-publications",
        "/api/v1/knowledge-bases/{base_id}/compilation",
        "/api/v1/knowledge-bases/{base_id}/enrichment",
        "/api/v1/knowledge-bases/{base_id}/index-profile",
        "/api/v1/knowledge-bases/{base_id}/documents/metadata",
        "/api/v1/knowledge-bases/{base_id}/documents/reprocess",
        "/api/v1/knowledge-bases/{base_id}/documents/{document_id}/chunking",
        "/api/v1/knowledge-bases/{base_id}/documents/{document_id}/metadata",
        "/api/v1/knowledge-bases/{base_id}/documents/{document_id}/versions/{version_id}/artifacts",
        "/api/v1/knowledge-bases/{base_id}/documents/{document_id}/versions/{version_id}/source-view",
        "/api/v1/knowledge-bases/{knowledge_base_id}/document-deletions",
        "/api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}/chunks",
        "/api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}/chunk-mutations",
        "/api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}/info",
        "/api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}/previews/{version_id}",
        "/api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}/versions/{version_id}/assets/{asset_id}",
        "/api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}/versions/{version_id}/download",
        "/api/v1/knowledge-bases/{knowledge_base_id}/document-batch-operations",
        "/api/v1/knowledge-operations/{operation_id}",
        "/api/v1/knowledge-ingestions/{job_id}/retry",
        "/api/v1/workspaces",
        "/api/v1/workspaces/{workspace_id}",
        "/api/v1/workspaces/{workspace_id}/relink",
    }
    assert set(schema["paths"]["/api/v1/workspaces"]) == {"get", "post"}
    assert set(schema["paths"]["/api/v1/workspaces/{workspace_id}"]) == {"get", "patch"}
    assert set(schema["paths"]["/api/v1/workspaces/{workspace_id}/relink"]) == {"post"}
    assert set(schema["paths"]["/api/v1/knowledge-ingestions/{job_id}"]) == {"get"}
    assert set(schema["paths"]["/api/v1/knowledge-ingestions/{job_id}/retry"]) == {"post"}

    captured = "\n".join(
        [
            public_on_internal.text,
            malformed.text,
            invalid.text,
            created.text,
            wrong_host.text,
            disallowed_origin.text,
            json.dumps(schema),
        ]
    )
    for secret in (
        str(selected_path),
        "private-marker-9713",
        PUBLIC_TOKEN,
        TAURI_TOKEN,
        "postgresql+psycopg:",
        "canonicalRootPrivate",
        "canonicalRootKeyPrivate",
        "selectedPath",
    ):
        assert secret not in captured


def test_logging_filter_redacts_bearer_database_and_selected_path_values() -> None:
    marker = "C:/private-marker-1245/workspace"
    record = logging.LogRecord(
        name="api-server.security-test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=(
            "Authorization: Bearer test-token-556 "
            "database_url=postgresql+psycopg://user:password@127.0.0.1:5432/opendesign "
            f"selectedPath={marker}"
        ),
        args=(),
        exc_info=None,
    )

    assert SensitiveValueRedactingFilter().filter(record)
    message = record.getMessage()
    for secret in ("test-token-556", "password", marker, "private-marker-1245"):
        assert secret not in message
