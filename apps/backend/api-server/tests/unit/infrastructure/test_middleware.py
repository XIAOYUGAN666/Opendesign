from __future__ import annotations

from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from tests.unit.infrastructure.test_settings import make_settings


def test_cors_preflight_allows_public_delete_contract(tmp_path) -> None:
    app = create_app(make_settings(api_server_data_dir=str(tmp_path)))

    async def skip_database_health() -> None:
        return None

    app.state.database_health_check = skip_database_health
    with TestClient(app) as client:
        response = client.options(
            "/api/v1/knowledge-bases/00000000-0000-4000-8000-000000000001",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "DELETE",
                "Access-Control-Request-Headers": "authorization",
            },
        )

    assert response.status_code == 200
    assert "DELETE" in response.headers["access-control-allow-methods"]


def test_cors_preflight_allows_url_ingestion_idempotency_key(tmp_path) -> None:
    app = create_app(make_settings(api_server_data_dir=str(tmp_path)))

    async def skip_database_health() -> None:
        return None

    app.state.database_health_check = skip_database_health
    with TestClient(app) as client:
        response = client.options(
            "/api/v1/knowledge-bases/00000000-0000-4000-8000-000000000001/url-ingestions",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": ("authorization,content-type,idempotency-key"),
            },
        )

    assert response.status_code == 200
    assert "idempotency-key" in response.headers["access-control-allow-headers"].lower()
