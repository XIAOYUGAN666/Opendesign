from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import Body, FastAPI
from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from src.modules.common.exceptions import ApiAuthorizationDenied
from tests.unit.infrastructure.test_settings import make_settings


async def skip_database_health() -> None:
    return None


def create_unit_test_app(data_dir: Path, **settings_overrides: object) -> FastAPI:
    app = create_app(make_settings(api_server_data_dir=str(data_dir), **settings_overrides))
    app.state.database_health_check = skip_database_health
    return app


def test_ready_endpoint_has_only_safe_readiness_data(tmp_path: Path) -> None:
    with TestClient(create_unit_test_app(tmp_path)) as client:
        response = client.get("/ok")

    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "service": "api-server",
        "schemaVersion": 1,
        "capabilities": {
            "knowledgeCatalog": "ready",
            "knowledgeIngestion": "configurationRequired",
            "knowledgeRetrieval": "configurationRequired",
        },
    }


def test_domain_error_uses_stable_redacted_envelope(tmp_path: Path) -> None:
    app = create_unit_test_app(tmp_path)

    @app.get("/_test/domain-error", include_in_schema=False)
    async def raise_domain_error() -> None:
        raise ApiAuthorizationDenied()

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/_test/domain-error")

    body = response.json()
    assert response.status_code == 403
    assert body["error"] == {
        "category": "API_AUTHORIZATION_DENIED",
        "retryable": False,
        "correlationId": response.headers["x-correlation-id"],
        "details": {},
    }
    assert "token" not in response.text.lower()


def test_validation_error_does_not_echo_raw_input_or_context(tmp_path: Path) -> None:
    app = create_unit_test_app(tmp_path)

    @app.post("/_test/validation", include_in_schema=False)
    async def validate_number(value: Annotated[int, Body()]) -> dict[str, int]:
        return {"value": value}

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/_test/validation", json="raw-secret-value")

    assert response.status_code == 422
    assert response.json()["error"]["category"] == "API_CONTRACT_VIOLATION"
    assert "raw-secret-value" not in response.text
    assert "ctx" not in response.text


def test_production_disables_openapi_and_rejects_untrusted_hosts(tmp_path: Path) -> None:
    app = create_unit_test_app(tmp_path, api_server_environment="production")

    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/ok", headers={"host": "example.com"}).status_code == 400
