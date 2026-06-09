from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pypdf.errors import ParseError

from backend.main import app
import app.api.deps as api_deps
import app.api.routers.attachments as attachments_router
from app.api.routers.attachments import _registry
from app.attachments.validation import MAX_SINGLE_FILE_BYTES


PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe"
    b"\x02\xfe\xa7E\x81\x84\x00\x00\x00\x00IEND\xaeB`\x82"
)


def attachment_settings(tmp_path: Path, *, model_capability: dict | None = None):
    return SimpleNamespace(
        attachment_db_path=tmp_path / "attachments.sqlite",
        attachment_storage_root=tmp_path / "files",
        default_model="mock:assistant",
        model_policy={
            "attachment_capabilities": {
                "models": {
                    "mock:assistant": model_capability
                    or {
                        "image": False,
                        "pdf": False,
                        "text": True,
                        "max_text_chars": 1000,
                    }
                }
            }
        },
    )


def model_form(model_id: str = "mock:assistant") -> dict[str, str]:
    return {"model_id": model_id}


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
    body = response.json()
    assert body["default_model"] == "openai:gpt-4.1-mini"
    assert body["models"] == [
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


def test_attachment_capabilities_uses_model_policy_default_model(monkeypatch):
    monkeypatch.setattr(
        api_deps,
        "SETTINGS",
        SimpleNamespace(
            default_model="mock:assistant",
            model_policy={
                "default_model": "openai:gpt-4.1",
                "attachment_capabilities": {
                    "models": {
                        "mock:assistant": {"image": False, "pdf": False, "text": True},
                        "openai:gpt-4.1": {"image": True, "pdf": True, "text": True},
                    }
                },
            },
        ),
    )
    client = TestClient(app)

    response = client.get("/api/models/attachment-capabilities")

    assert response.status_code == 200
    body = response.json()
    assert body["default_model"] == "openai:gpt-4.1"
    assert body["models"][1]["name"] == "openai:gpt-4.1"
    assert body["models"][1]["image"] is True
    assert body["models"][1]["pdf"] is True


def test_attachment_capabilities_fail_closed_when_text_flag_is_missing(monkeypatch, tmp_path: Path):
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
                        "mock:assistant": {"image": False, "pdf": False},
                    }
                },
            },
        ),
    )
    client = TestClient(app)

    capabilities = client.get("/api/models/attachment-capabilities").json()
    upload = client.post(
        "/api/threads/thread-missing-text/attachments",
        data=model_form(),
        files={"file": ("notes.md", b"# Notes\nhello", "text/markdown")},
    )

    assert capabilities["models"][0]["text"] is False
    assert upload.status_code == 200
    rejected = upload.json()
    assert rejected["status"] == "rejected"
    assert "model mock:assistant does not support text" in rejected["error_message"]


def test_attachment_capabilities_do_not_synthesize_missing_policy_default(
    monkeypatch,
    tmp_path: Path,
):
    monkeypatch.setattr(
        api_deps,
        "SETTINGS",
        SimpleNamespace(
            attachment_db_path=tmp_path / "attachments.sqlite",
            attachment_storage_root=tmp_path / "files",
            default_model="mock:assistant",
            model_policy={
                "default_model": "missing:model",
                "attachment_capabilities": {
                    "models": {
                        "openai:gpt-4.1": {"image": True, "pdf": True, "text": True},
                    }
                },
            },
        ),
    )
    client = TestClient(app)

    capabilities = client.get("/api/models/attachment-capabilities").json()
    upload = client.post(
        "/api/threads/thread-missing-default/attachments",
        data=model_form("missing:model"),
        files={"file": ("notes.md", b"# Notes\nhello", "text/markdown")},
    )

    assert capabilities["default_model"] == "missing:model"
    assert [model["name"] for model in capabilities["models"]] == ["openai:gpt-4.1"]
    assert upload.status_code == 400
    assert upload.json()["detail"] == "unknown attachment model: missing:model"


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
        attachment_settings(tmp_path),
    )
    client = TestClient(app)

    upload = client.post(
        "/api/threads/thread-a/attachments",
        data=model_form(),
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

    metadata_after_delete = client.get(
        f"/api/threads/thread-a/attachments/{attachment_id}"
    )
    content_after_delete = client.get(
        f"/api/threads/thread-a/attachments/{attachment_id}/content"
    )
    download_after_delete = client.get(
        f"/api/threads/thread-a/attachments/{attachment_id}/download"
    )
    rename_after_delete = client.patch(
        f"/api/threads/thread-a/attachments/{attachment_id}",
        json={"display_name": "leaked.md"},
    )
    assert metadata_after_delete.status_code == 404
    assert content_after_delete.status_code == 404
    assert download_after_delete.status_code == 404
    assert rename_after_delete.status_code == 404


def test_attachment_rejected_upload_remains_listed_with_original_download(
    monkeypatch,
    tmp_path: Path,
):
    monkeypatch.setattr(api_deps, "SETTINGS", attachment_settings(tmp_path))
    client = TestClient(app)

    upload = client.post(
        "/api/threads/thread-rejected/attachments",
        data=model_form(),
        files={"file": ("dot.png", PNG_1X1, "image/png")},
    )

    assert upload.status_code == 200
    rejected = upload.json()
    attachment_id = rejected["attachment_id"]
    assert rejected["status"] == "rejected"
    assert rejected["kind"] == "image"
    assert "does not support image" in rejected["error_message"]

    listed = client.get("/api/threads/thread-rejected/attachments").json()
    assert [item["status"] for item in listed["items"]] == ["rejected"]
    assert listed["items"][0]["attachment_id"] == attachment_id

    content = client.get(
        f"/api/threads/thread-rejected/attachments/{attachment_id}/content"
    )
    download = client.get(
        f"/api/threads/thread-rejected/attachments/{attachment_id}/download"
    )
    assert content.status_code == 404
    assert download.status_code == 200
    assert download.content == PNG_1X1


def test_attachment_upload_uses_requested_model_capability(monkeypatch, tmp_path: Path):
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
                            "text": False,
                        },
                        "openai:gpt-4.1": {
                            "image": True,
                            "pdf": False,
                            "text": True,
                        },
                    }
                }
            },
        ),
    )
    client = TestClient(app)

    rejected = client.post(
        "/api/threads/thread-model/attachments",
        data=model_form(),
        files={"file": ("notes.md", b"# Notes\nhello", "text/markdown")},
    ).json()
    accepted = client.post(
        "/api/threads/thread-model/attachments",
        data={"model_id": "openai:gpt-4.1"},
        files={"file": ("notes.md", b"# Notes\nhello", "text/markdown")},
    ).json()

    assert rejected["status"] == "rejected"
    assert "model mock:assistant does not support text" in rejected["error_message"]
    assert accepted["status"] == "ready"
    assert accepted["model_input_mode"] == "text"


def test_attachment_upload_requires_model_id(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(api_deps, "SETTINGS", attachment_settings(tmp_path))
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-missing-model/attachments",
        files={"file": ("notes.md", b"# Notes\nhello", "text/markdown")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "model_id is required"


def test_attachment_upload_rejects_unknown_requested_model(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(api_deps, "SETTINGS", attachment_settings(tmp_path))
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-unknown-model/attachments",
        data={"model_id": "unknown:model"},
        files={"file": ("notes.md", b"# Notes\nhello", "text/markdown")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "unknown attachment model: unknown:model"


def test_malformed_image_upload_is_rejected_not_500(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        api_deps,
        "SETTINGS",
        attachment_settings(
            tmp_path,
            model_capability={
                "image": True,
                "pdf": False,
                "text": True,
                "max_text_chars": 1000,
            },
        ),
    )
    client = TestClient(app, raise_server_exceptions=False)

    upload = client.post(
        "/api/threads/thread-bad-image/attachments",
        data=model_form(),
        files={"file": ("bad.png", b"\x89PNG\r\n\x1a\nnot an image", "image/png")},
    )

    assert upload.status_code == 200
    rejected = upload.json()
    assert rejected["status"] == "rejected"
    assert rejected["error_message"]
    assert "attachment conversion failed:" in rejected["error_message"]
    listed = client.get("/api/threads/thread-bad-image/attachments").json()
    assert listed["items"][0]["attachment_id"] == rejected["attachment_id"]
    assert listed["items"][0]["status"] == "rejected"


def test_malformed_pdf_upload_is_rejected_not_500(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        api_deps,
        "SETTINGS",
        attachment_settings(
            tmp_path,
            model_capability={
                "image": False,
                "pdf": True,
                "text": True,
                "max_pdf_pages": 20,
                "max_text_chars": 1000,
            },
        ),
    )
    client = TestClient(app, raise_server_exceptions=False)

    upload = client.post(
        "/api/threads/thread-bad-pdf/attachments",
        data=model_form(),
        files={"file": ("bad.pdf", b"%PDF-1.4\nnot a real pdf", "application/pdf")},
    )

    assert upload.status_code == 200
    rejected = upload.json()
    assert rejected["status"] == "rejected"
    assert rejected["error_message"]
    assert "attachment conversion failed:" in rejected["error_message"]
    listed = client.get("/api/threads/thread-bad-pdf/attachments").json()
    assert listed["items"][0]["attachment_id"] == rejected["attachment_id"]
    assert listed["items"][0]["status"] == "rejected"


def test_pdf_parse_error_upload_is_rejected_not_500(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        api_deps,
        "SETTINGS",
        attachment_settings(
            tmp_path,
            model_capability={
                "image": False,
                "pdf": True,
                "text": True,
                "max_pdf_pages": 20,
                "max_text_chars": 1000,
            },
        ),
    )

    def fail_pdf_conversion(*args: object, **kwargs: object) -> None:
        raise ParseError("bad cross-reference table")

    monkeypatch.setattr(attachments_router, "convert_pdf", fail_pdf_conversion)
    client = TestClient(app, raise_server_exceptions=False)

    upload = client.post(
        "/api/threads/thread-parse-error-pdf/attachments",
        data=model_form(),
        files={"file": ("bad.pdf", b"%PDF-1.4\nparse error", "application/pdf")},
    )

    assert upload.status_code == 200
    rejected = upload.json()
    assert rejected["status"] == "rejected"
    assert "attachment conversion failed:" in rejected["error_message"]


def test_attachment_upload_rejects_invalid_extension(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(api_deps, "SETTINGS", attachment_settings(tmp_path))
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-a/attachments",
        data=model_form(),
        files={"file": ("notes.exe", b"hello", "application/octet-stream")},
    )

    assert response.status_code == 400


def test_attachment_upload_respects_model_max_file_bytes(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        api_deps,
        "SETTINGS",
        attachment_settings(
            tmp_path,
            model_capability={
                "image": False,
                "pdf": False,
                "text": True,
                "max_file_bytes": 5,
                "max_text_chars": 1000,
            },
        ),
    )
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-a/attachments",
        data=model_form(),
        files={"file": ("notes.md", b"# Notes\nhello", "text/markdown")},
    )

    assert response.status_code == 400
    assert "too large" in response.json()["detail"]


def test_attachment_upload_uses_model_max_file_bytes_above_global_default(
    monkeypatch,
    tmp_path: Path,
):
    monkeypatch.setattr(
        api_deps,
        "SETTINGS",
        attachment_settings(
            tmp_path,
            model_capability={
                "image": False,
                "pdf": False,
                "text": True,
                "max_file_bytes": MAX_SINGLE_FILE_BYTES + 1,
                "max_text_chars": MAX_SINGLE_FILE_BYTES + 2,
            },
        ),
    )
    client = TestClient(app)

    response = client.post(
        "/api/threads/thread-large-model-budget/attachments",
        data=model_form(),
        files={"file": ("large.txt", b"x" * (MAX_SINGLE_FILE_BYTES + 1), "text/plain")},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_attachment_thread_cleanup_removes_records_and_files(
    monkeypatch,
    tmp_path: Path,
):
    monkeypatch.setattr(api_deps, "SETTINGS", attachment_settings(tmp_path))
    client = TestClient(app)
    upload = client.post(
        "/api/threads/thread-cleanup/attachments",
        data=model_form(),
        files={"file": ("notes.md", b"# Notes\nhello", "text/markdown")},
    )
    assert upload.status_code == 200
    thread_dir = tmp_path / "files" / "thread-cleanup"
    assert thread_dir.exists()

    cleanup = client.delete("/api/threads/thread-cleanup/attachments")

    assert cleanup.status_code == 200
    assert cleanup.json() == {"thread_id": "thread-cleanup", "deleted": True}
    assert client.get("/api/threads/thread-cleanup/attachments").json()["items"] == []
    assert not thread_dir.exists()


def test_attachment_cleanup_rejects_invalid_thread_id(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(api_deps, "SETTINGS", attachment_settings(tmp_path))
    client = TestClient(app, raise_server_exceptions=False)

    response = client.delete("/api/threads/%2E/attachments")

    assert response.status_code == 400


def test_attachment_upload_rejects_invalid_thread_id(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(api_deps, "SETTINGS", attachment_settings(tmp_path))
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post(
        "/api/threads/%2E/attachments",
        data=model_form(),
        files={"file": ("notes.md", b"# Notes\nhello", "text/markdown")},
    )

    assert response.status_code == 400
