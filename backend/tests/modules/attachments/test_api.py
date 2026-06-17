from pathlib import Path

from fastapi.testclient import TestClient

from app.api.app import app
from app.modules.attachments.service import AttachmentService


def test_attachment_upload_download_and_delete(monkeypatch, tmp_path: Path):
    service = AttachmentService(root=tmp_path)
    monkeypatch.setattr("app.modules.attachments.api.attachment_service", lambda: service)
    client = TestClient(app)

    upload = client.post(
        "/api/attachments",
        data={"thread_id": "thread-a"},
        files={"file": ("beam.png", b"png-bytes", "image/png")},
    )
    assert upload.status_code == 200
    body = upload.json()
    assert body["thread_id"] == "thread-a"
    assert body["mime_type"] == "image/png"
    assert body["virtual_path"].startswith("/attachments/")

    download = client.get(f"/api/attachments/{body['attachment_id']}")
    assert download.status_code == 200
    assert download.content == b"png-bytes"

    deleted = client.delete(f"/api/attachments/{body['attachment_id']}")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}


def test_attachment_upload_rejects_missing_thread_id(monkeypatch, tmp_path: Path):
    service = AttachmentService(root=tmp_path)
    monkeypatch.setattr("app.modules.attachments.api.attachment_service", lambda: service)
    client = TestClient(app)

    response = client.post(
        "/api/attachments",
        files={"file": ("beam.png", b"png-bytes", "image/png")},
    )

    assert response.status_code == 422
