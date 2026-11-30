from io import BytesIO
from pathlib import Path

from tests.integration.attachments.test_attachment_api import attachment_client, upload
from tests.integration.workspaces.test_workspace_runtime_binding import AGENT_TOKEN, PUBLIC_TOKEN, _headers

__all__ = ["attachment_client"]


def test_failed_finalize_never_becomes_ready(attachment_client):
    client, scope = attachment_client
    client.app.state.attachment_settings.attachment_max_file_bytes = 4
    created = client.post(
        "/api/internal/v1/attachments/uploads",
        headers=_headers(AGENT_TOKEN),
        json={"scope": scope, "upload": {"filename": "too-large.bin"}},
    ).json()
    base = f"/api/v1/attachments/{created['id']}"
    result = client.put(
        base + "/content",
        headers=_headers(PUBLIC_TOKEN),
        files={"file": ("too-large.bin", BytesIO(b"12345"))},
    )
    assert result.status_code == 413
    assert client.get(base, headers=_headers(PUBLIC_TOKEN)).json()["status"] == "failed"
    assert client.post(base + "/seal", headers=_headers(PUBLIC_TOKEN)).status_code == 409


def test_integrity_failure_keeps_history_id(attachment_client):
    client, scope = attachment_client
    attachment_id = upload(client, scope)
    base = f"/api/v1/attachments/{attachment_id}"
    client.post(base + "/seal", headers=_headers(PUBLIC_TOKEN))
    path = (
        Path(client.app.state.api_server_data_dir)
        / "attachments"
        / attachment_id.replace("-", "")
        / "original"
    )
    path.write_bytes(b"damaged")
    result = client.get(base + "/content", headers=_headers(PUBLIC_TOKEN))
    assert result.status_code == 409
    assert result.json()["error"]["category"] == "ATTACHMENT_INTEGRITY_ERROR"
    assert client.get(base, headers=_headers(PUBLIC_TOKEN)).json()["id"] == attachment_id
