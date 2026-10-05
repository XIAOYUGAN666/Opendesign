from unittest.mock import AsyncMock
from uuid import uuid4
import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient
from app.control_api import attachments
from app.attachments.contracts_generated import AttachmentScope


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
