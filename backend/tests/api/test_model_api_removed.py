from __future__ import annotations

from backend.main import app
from fastapi.testclient import TestClient


def test_self_built_model_catalog_api_is_removed() -> None:
    client = TestClient(app)

    assert client.get("/api/models").status_code == 404


def test_thread_model_selection_api_is_removed() -> None:
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-a/model-selection",
        json={"mode": "manual", "model_id": "openai:gpt-5.4"},
    )

    assert response.status_code == 404
