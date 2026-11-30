from unittest.mock import AsyncMock
from uuid import uuid4
import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient
from src.interfaces.langgraph.routes import attachments
from src.agent.attachments.contracts_generated import AttachmentScope
from src.agent.models.environment import ModelEnvironment


def test_ui_scope_cannot_be_forged_and_runtime_token_is_not_ui(monkeypatch):
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:2024")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-fixture")
    resolver = AsyncMock()
    monkeypatch.setattr(attachments, "resolve_attachment_scope", resolver)
    client = TestClient(Starlette(routes=attachments.routes), base_url="http://127.0.0.1:2024")
    body = {"threadId": str(uuid4()), "upload": {"filename": "data.txt"}, "workspaceId": str(uuid4())}
    assert (
        client.post(
            "/attachments/uploads", json=body, headers={"Authorization": "Bearer ui-fixture"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/attachments/uploads", json=body, headers={"Authorization": "Bearer runtime-fixture"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/attachments/uploads",
            content=b"x" * 8193,
            headers={"Authorization": "Bearer ui-fixture"},
        ).status_code
        == 413
    )
    resolver.assert_not_awaited()


def test_terra_attachment_capabilities_are_available_to_the_ui(monkeypatch):
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:2024")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-fixture")
    monkeypatch.setattr(attachments, "resolve_attachment_scope", AsyncMock())
    monkeypatch.setattr(
        attachments,
        "load_model_environment",
        lambda: ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture"),
    )
    client = TestClient(Starlette(routes=attachments.routes), base_url="http://127.0.0.1:2024")

    response = client.get(
        "/attachments/capabilities",
        params={"threadId": str(uuid4()), "model": "openai:gpt-6.1-terra"},
        headers={"Authorization": "Bearer ui-fixture"},
    )

    assert response.status_code == 200
    assert response.json()["direct_images"] is True
    assert response.json()["direct_pdf"] is True
