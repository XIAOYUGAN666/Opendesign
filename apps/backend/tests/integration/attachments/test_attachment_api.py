from io import BytesIO
from uuid import UUID, uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, select

from src.interfaces.api.app_factory import create_app
from src.modules.attachments.models import (
    ChatAttachment,
    ChatAttachmentExtraction,
    ChatAttachmentReference,
)
from tests.integration.workspaces.test_workspace_runtime_binding import (
    AGENT_TOKEN,
    PUBLIC_TOKEN,
    TAURI_TOKEN,
    _headers,
    _migration_config,
    _settings,
)


@pytest.fixture
def attachment_client(postgres_url, tmp_path):
    command.upgrade(_migration_config(postgres_url), "head")
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        workspace = client.post(
            "/api/v1/workspaces",
            headers=_headers(PUBLIC_TOKEN),
            json={"kind": "managed", "name": "attachment test"},
        ).json()
        scope = {
            "workspaceId": workspace["id"],
            "workspaceBindingVersion": workspace["primaryWorkspace"]["bindingVersion"],
            "threadId": str(uuid4()),
        }
        yield client, scope
    engine = create_engine(postgres_url)
    try:
        with engine.begin() as connection:
            owned = select(ChatAttachment.id).where(
                ChatAttachment.workspace_id == UUID(scope["workspaceId"])
            )
            connection.execute(
                delete(ChatAttachmentExtraction).where(
                    ChatAttachmentExtraction.attachment_id.in_(owned)
                )
            )
            connection.execute(
                delete(ChatAttachmentReference).where(
                    ChatAttachmentReference.attachment_id.in_(owned)
                )
            )
            connection.execute(
                delete(ChatAttachment).where(
                    ChatAttachment.workspace_id == UUID(scope["workspaceId"])
                )
            )
    finally:
        engine.dispose()


def upload(client, scope, payload=b"attachment known text", filename="结构.txt"):
    created = client.post(
        "/api/internal/v1/attachments/uploads",
        headers=_headers(AGENT_TOKEN),
        json={"scope": scope, "upload": {"filename": filename, "mimeType": "text/plain"}},
    )
    assert created.status_code == 201, created.text
    attachment_id = created.json()["id"]
    finalized = client.put(
        f"/api/v1/attachments/{attachment_id}/content",
        headers=_headers(PUBLIC_TOKEN),
        files={"file": (filename, BytesIO(payload), "text/plain")},
    )
    assert finalized.status_code == 200, finalized.text
    return attachment_id


def test_upload_seal_claim_and_authenticated_download(attachment_client):
    client, scope = attachment_client
    attachment_id = upload(client, scope)
    base = f"/api/v1/attachments/{attachment_id}"
    assert client.get(base + "/content").status_code == 401
    assert client.get(base + "/content", headers=_headers(TAURI_TOKEN)).status_code == 403
    sealed = client.post(base + "/seal", headers=_headers(PUBLIC_TOKEN))
    assert sealed.json()["status"] == "sealed"
    request = {
        "scope": scope,
        "claim": {"messageId": "not-a-uuid", "attachmentIds": [attachment_id]},
    }
    for _ in range(2):
        response = client.post(
            "/api/internal/v1/attachments/claims", headers=_headers(AGENT_TOKEN), json=request
        )
        assert response.status_code == 200, response.text
        assert response.json()["attachments"][0]["status"] == "referenced"
    assert client.delete(base, headers=_headers(PUBLIC_TOKEN)).status_code == 409
    result = client.get(base + "/content", headers=_headers(PUBLIC_TOKEN))
    assert result.content == b"attachment known text"
    assert "private" not in client.get(base, headers=_headers(PUBLIC_TOKEN)).text
    request["scope"] = {**scope, "threadId": str(uuid4())}
    assert (
        client.post(
            "/api/internal/v1/attachments/claims", headers=_headers(AGENT_TOKEN), json=request
        ).status_code
        == 404
    )


def test_public_cannot_mint_trusted_thread_scope_and_cancel_is_idempotent(attachment_client):
    client, scope = attachment_client
    assert (
        client.post(
            "/api/internal/v1/attachments/uploads",
            headers=_headers(PUBLIC_TOKEN),
            json={"scope": scope, "upload": {"filename": "x"}},
        ).status_code
        == 403
    )
    attachment_id = upload(client, scope)
    base = f"/api/v1/attachments/{attachment_id}"
    assert client.delete(base, headers=_headers(PUBLIC_TOKEN)).status_code == 204
    assert client.delete(base, headers=_headers(PUBLIC_TOKEN)).status_code == 204
    assert client.get(base + "/content", headers=_headers(PUBLIC_TOKEN)).status_code == 409


def test_multipart_body_is_bounded_before_spooling(attachment_client):
    client, scope = attachment_client
    client.app.state.attachment_settings.attachment_max_file_bytes = 8
    created = client.post(
        "/api/internal/v1/attachments/uploads",
        headers=_headers(AGENT_TOKEN),
        json={"scope": scope, "upload": {"filename": "large.txt", "mimeType": "text/plain"}},
    )
    attachment_id = created.json()["id"]
    response = client.put(
        f"/api/v1/attachments/{attachment_id}/content",
        headers=_headers(PUBLIC_TOKEN),
        files={"file": ("large.txt", BytesIO(b"x" * 70000), "text/plain")},
    )
    assert response.status_code == 413
    assert response.json()["detail"] == "ATTACHMENT_TOO_LARGE"
    view = client.get(f"/api/v1/attachments/{attachment_id}", headers=_headers(PUBLIC_TOKEN))
    assert view.json()["status"] == "uploading"
