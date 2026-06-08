from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend.main import app
import app.api.deps as api_deps
from app.api.routers.attachments import _registry


def test_attachment_capabilities_empty_policy_falls_back_to_configured_default(
    monkeypatch,
):
    monkeypatch.setattr(
        api_deps,
        "SETTINGS",
        SimpleNamespace(
            default_model="openai:gpt-4.1-mini",
            model_policy={},
        ),
    )
    client = TestClient(app)

    response = client.get("/api/models/attachment-capabilities")

    assert response.status_code == 200
    assert response.json()["models"] == [
        {
            "name": "openai:gpt-4.1-mini",
            "image": False,
            "pdf": False,
            "text": True,
            "max_file_bytes": 20 * 1024 * 1024,
            "max_pdf_pages": 20,
            "max_text_chars": 80_000,
            "native_pdf": False,
        }
    ]


def test_attachment_capabilities_requires_configured_default_model(monkeypatch):
    monkeypatch.setattr(
        api_deps,
        "SETTINGS",
        SimpleNamespace(
            default_model="",
            model_policy={},
        ),
    )

    with pytest.raises(RuntimeError, match="attachment capabilities require default_model"):
        _registry()


def test_attachment_upload_list_download_and_soft_delete(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        api_deps,
        "SETTINGS",
        SimpleNamespace(
            attachment_db_path=tmp_path / "attachments.sqlite",
            attachment_storage_root=tmp_path / "files",
            default_model="mock:assistant",
            model_policy={
                "attachment_capabilities": {
                    "models": {
                        "mock:assistant": {
                            "image": False,
                            "pdf": False,
                            "text": True,
                            "max_text_chars": 1000,
                        }
                    }
                }
            },
        ),
    )
    client = TestClient(app)

    upload = client.post(
        "/api/threads/thread-a/attachments",
        files={"file": ("notes.md", b"# Notes\nhello", "text/markdown")},
    )
    assert upload.status_code == 200
    uploaded = upload.json()
    attachment_id = uploaded["attachment_id"]
    assert uploaded["status"] == "ready"
    assert uploaded["kind"] == "text"
    assert uploaded["char_count"] == 13

    listed = client.get("/api/threads/thread-a/attachments").json()
    assert [item["attachment_id"] for item in listed["items"]] == [attachment_id]

    content = client.get(f"/api/threads/thread-a/attachments/{attachment_id}/content")
    assert content.status_code == 200
    assert "hello" in content.json()["text"]

    download = client.get(f"/api/threads/thread-a/attachments/{attachment_id}/download")
    assert download.status_code == 200
    assert download.content == b"# Notes\nhello"

    renamed = client.patch(
        f"/api/threads/thread-a/attachments/{attachment_id}",
        json={"display_name": "project-notes.md"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["display_name"] == "project-notes.md"

    deleted = client.delete(f"/api/threads/thread-a/attachments/{attachment_id}")
    assert deleted.status_code == 200
    assert deleted.json()["status"] == "deleted"
    assert client.get("/api/threads/thread-a/attachments").json()["items"] == []
