from __future__ import annotations

from pathlib import Path

from alembic import command
from fastapi.testclient import TestClient

from src.interfaces.api.app_factory import create_app
from tests.integration.knowledge.test_knowledge_catalog_api import HEADERS, _config, _settings


def test_knowledge_routes_require_public_bearer_and_openapi_is_safe(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        assert client.get("/api/v1/knowledge-bases").status_code == 401
        assert (
            client.get(
                "/api/v1/knowledge-bases",
                headers={"authorization": "Bearer tauri-token-for-integration-tests"},
            ).status_code
            == 403
        )
        policy = client.get(
            "/api/v1/knowledge-ingestion-policy",
            headers={"authorization": "Bearer public-token-for-integration-tests"},
        )
        assert policy.status_code == 200
        formats = policy.json()["formats"]
        assert [item["extension"] for item in formats] == sorted(
            item["extension"] for item in formats
        )
        assert (
            client.get(
                "/api/v1/knowledge-ingestion-policy",
                headers={**HEADERS, "host": "evil.example"},
            ).status_code
            == 400
        )
        preflight = client.options(
            "/api/v1/knowledge-bases",
            headers={
                "origin": "http://localhost:3000",
                "access-control-request-method": "GET",
            },
        )
        assert preflight.headers["access-control-allow-origin"] == "http://localhost:3000"
        openapi = client.get("/openapi.json").text
    for forbidden in (
        "fullSourceUrlPrivate",
        "artifactRoot",
        "providerRequestIds",
        "selectedPath",
        "qdrantPayload",
        "pointIds",
        "vectors",
        "token=private",
    ):
        assert forbidden not in openapi
    knowledge_paths = {
        path: methods
        for path, methods in client.app.openapi()["paths"].items()
        if "/knowledge-" in path
    }
    assert sum("delete" in methods for methods in knowledge_paths.values()) == 2
