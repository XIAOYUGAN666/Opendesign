from __future__ import annotations

import asyncio
import importlib
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import backend.main
import pytest
from backend.main import app
from fastapi.testclient import TestClient

import app.modules.attachments.api as attachments_api
import app.modules.conversations.api as conversations_api
from app.modules.audit.repository import AuditLogRepository
from app.modules.conversations.repository import ThreadCapabilityStore
from app.modules.knowledge.storage.repository import KnowledgeRepository


def _project_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "langgraph.json").is_file():
            return parent
    raise AssertionError("Could not locate project root")


def settings_with_admin_db(db_path: Path) -> SimpleNamespace:
    return SimpleNamespace(
        admin_db_path=db_path,
        knowledge_storage_root=db_path.parent / "knowledge-files",
        knowledge_vectorstore_path=db_path.parent / "knowledge-vectorstore",
        knowledge_embedding_model="text-embedding-3-small",
    )


def test_auxiliary_api_app_is_exposed_from_api_package():
    from app.api.app import app as api_app

    assert backend.main.app is api_app
    assert app is api_app


def test_attachment_router_smoke_returns_capabilities_and_empty_thread(
    monkeypatch,
    tmp_path: Path,
):
    monkeypatch.setattr(
        attachments_api,
        "SETTINGS",
        SimpleNamespace(
            attachment_db_path=tmp_path / "attachments.sqlite",
            attachment_storage_root=tmp_path / "attachments",
            default_model="openai:gpt-5.4-mini",
            attachment_capabilities={
                "models": {
                    "openai:gpt-5.4-mini": {
                        "image": False,
                        "pdf": False,
                        "text": True,
                    }
                }
            },
        ),
    )
    client = TestClient(app)

    capabilities_response = client.get("/api/models/attachment-capabilities")
    attachments_response = client.get("/api/threads/thread-a/attachments")

    assert capabilities_response.status_code == 200
    assert isinstance(capabilities_response.json()["models"], list)
    assert capabilities_response.json()["models"]
    assert attachments_response.status_code == 200
    assert attachments_response.json() == {"thread_id": "thread-a", "items": []}


def test_models_router_is_not_exposed():
    response = TestClient(app).get("/api/models")

    assert response.status_code == 404


def test_admin_knowledge_sources_start_empty_and_accept_url(monkeypatch, tmp_path: Path):
    db_path = tmp_path / "admin.db"
    knowledge_router = importlib.import_module("app.modules.knowledge.api.router")
    monkeypatch.setattr(knowledge_router, "SETTINGS", settings_with_admin_db(db_path))
    client = TestClient(app)

    assert client.get("/api/admin/knowledge/sources").json() == {"items": []}

    create_response = client.post(
        "/api/admin/knowledge/urls",
        json={"urls": ["https://example.com/中文资料"], "parse_now": False},
    )

    assert create_response.status_code == 200
    body = create_response.json()
    assert body["summary"] == {"file": 0, "directory": 0, "url": 1}
    assert body["items"][0]["source_type"] == "url"
    assert body["items"][0]["display_name"] == "https://example.com/中文资料"
    assert client.get("/api/admin/knowledge/sources").json()["items"][0]["uri"] == (
        "https://example.com/中文资料"
    )


def test_admin_knowledge_exposes_status_jobs_and_config(monkeypatch, tmp_path: Path):
    db_path = tmp_path / "admin.db"
    knowledge_router = importlib.import_module("app.modules.knowledge.api.router")
    monkeypatch.setattr(knowledge_router, "SETTINGS", settings_with_admin_db(db_path))
    repo = KnowledgeRepository(db_path)
    repo.create_job(None, "parse")
    client = TestClient(app)

    status_response = client.get("/api/admin/knowledge/status")
    jobs_response = client.get("/api/admin/knowledge/jobs")
    logs_response = client.get("/api/admin/knowledge/logs")
    config_response = client.get("/api/admin/knowledge/config")
    save_response = client.put(
        "/api/admin/knowledge/config",
        json={
            "chunk_size": 800,
            "chunk_overlap": 120,
            "similarity_threshold": 0.25,
            "vector_weight": 0.4,
            "top_k": 6,
        },
    )

    assert status_response.status_code == 200
    assert status_response.json()["status"] == "indexing"
    assert jobs_response.json()["items"][0]["job_type"] == "parse"
    assert logs_response.json()["items"][0]["job_type"] == "parse"
    assert config_response.json()["chunk_size"] == 1000
    assert save_response.json() == {
        "chunk_size": 800,
        "chunk_overlap": 120,
        "similarity_threshold": 0.25,
        "vector_weight": 0.4,
        "top_k": 6,
    }


def test_admin_api_imports_local_knowledge_files(monkeypatch, tmp_path: Path):
    db_path = tmp_path / "admin.db"
    file_path = tmp_path / "项目说明.md"
    file_path.write_text("# 项目说明\n中文内容", encoding="utf-8")
    knowledge_router = importlib.import_module("app.modules.knowledge.api.router")
    monkeypatch.setattr(knowledge_router, "SETTINGS", settings_with_admin_db(db_path))
    client = TestClient(app)

    import_response = client.post(
        "/api/admin/knowledge/files/import-paths",
        json={"paths": [str(file_path)], "parse_now": False},
    )

    assert import_response.status_code == 200
    assert import_response.json()["summary"]["file"] == 1
    item = client.get("/api/admin/knowledge/sources").json()["items"][0]
    assert item["source_type"] == "file"
    assert item["display_name"] == "项目说明.md"
    assert Path(item["uri"]).is_file()


def test_admin_api_imports_user_provided_knowledge_sources(monkeypatch, tmp_path: Path):
    db_path = tmp_path / "admin.db"
    pdf_path = tmp_path / "项目说明.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 test")
    knowledge_router = importlib.import_module("app.modules.knowledge.api.router")
    monkeypatch.setattr(knowledge_router, "SETTINGS", settings_with_admin_db(db_path))
    client = TestClient(app)

    file_response = client.post(
        "/api/admin/knowledge/files/import-paths",
        json={"paths": [str(pdf_path)], "parse_now": False},
    )
    url_response = client.post(
        "/api/admin/knowledge/urls",
        json={"urls": ["https://example.com/project-note"], "parse_now": False},
    )

    assert file_response.status_code == 200
    assert url_response.status_code == 200
    items = client.get("/api/admin/knowledge/sources").json()["items"]
    assert {item["source_type"] for item in items} == {"file", "url"}
    assert any(
        item["source_type"] == "file"
        and item["metadata"]["original_path"] == str(pdf_path)
        for item in items
    )
    assert any(item["uri"] == "https://example.com/project-note" for item in items)


def test_thread_capabilities_are_persisted(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        conversations_api,
        "SETTINGS",
        settings_with_admin_db(tmp_path / "admin.db"),
    )
    client = TestClient(app)
    path = f"/api/threads/thread-capability-{tmp_path.name}/capabilities"

    put_response = client.put(
        path,
        json={"web_search_enabled": True, "knowledge_enabled": True},
    )
    get_response = client.get(path)

    assert put_response.status_code == 200
    assert get_response.status_code == 200
    assert get_response.json()["web_search_enabled"] is True
    assert get_response.json()["knowledge_enabled"] is True


def test_thread_capabilities_schema_uses_generic_fields_only(tmp_path: Path):
    db_path = tmp_path / "admin.db"
    store = ThreadCapabilityStore(db_path)

    saved = store.save(
        "thread-current-schema",
        web_search_enabled=True,
        knowledge_enabled=True,
    )

    with sqlite3.connect(db_path) as conn:
        columns = {
            row[1] for row in conn.execute("PRAGMA table_info(thread_capabilities)").fetchall()
        }
    assert saved["knowledge_enabled"] is True
    assert columns == {
        "thread_id",
        "web_search_enabled",
        "knowledge_enabled",
        "updated_at",
    }


def test_thread_capabilities_migrates_legacy_knowledge_columns(tmp_path: Path):
    db_path = tmp_path / "admin.db"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE thread_capabilities (
              thread_id TEXT PRIMARY KEY,
              rfem_mcp_enabled INTEGER NOT NULL,
              web_search_enabled INTEGER NOT NULL DEFAULT 0,
              dlubal_knowledge_enabled INTEGER NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT INTO thread_capabilities (
              thread_id, rfem_mcp_enabled, web_search_enabled,
              dlubal_knowledge_enabled, updated_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            ("existing-thread", 1, 1, 1, "2026-06-05T00:00:00+00:00"),
        )

    store = ThreadCapabilityStore(db_path)
    existing = store.get("existing-thread")

    with sqlite3.connect(db_path) as conn:
        columns = {
            row[1] for row in conn.execute("PRAGMA table_info(thread_capabilities)").fetchall()
        }
    assert existing["web_search_enabled"] is True
    assert existing["knowledge_enabled"] is True
    assert "rfem_mcp_enabled" not in columns
    assert "dlubal_knowledge_enabled" not in columns


def test_tool_audit_logs_include_thread_and_run_dimensions(tmp_path: Path):
    store = AuditLogRepository(tmp_path / "admin.db")

    store.record_tool_event(
        server="design",
        tool_name="mcp__design__create_member_load",
        decision="edit",
        args={"member_id": 8, "force": 12.5},
        thread_id="thread-a",
        run_id="run-123",
    )

    audit_log = store.list_tool_events()[0]
    assert audit_log["thread_id"] == "thread-a"
    assert audit_log["run_id"] == "run-123"
    assert audit_log["server"] == "design"
    assert audit_log["decision"] == "edit"
    assert json.loads(audit_log["args_json"]) == {"force": 12.5, "member_id": 8}


def test_admin_api_no_longer_exposes_mcp_admin_routes():
    client = TestClient(app)

    assert client.get("/api/admin/mcp/rfem").status_code == 404
    assert client.post("/api/admin/mcp/rfem/test").status_code == 404
    assert client.get("/api/admin/mcp/tools").status_code == 404
    assert client.get("/api/admin/mcp/audit").status_code == 404


def test_langgraph_config_mounts_admin_routes_with_agent_server():
    config_path = _project_root() / "langgraph.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))

    assert config["http"]["app"] == "./backend/main.py:app"


@pytest.mark.parametrize(
    ("path", "method_name"),
    [
        ("/api/admin/knowledge/sources", "list_sources"),
    ],
)
def test_admin_store_reads_are_offloaded_from_event_loop(
    monkeypatch,
    path: str,
    method_name: str,
):
    def store_read(self):
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return []
        raise AssertionError("blocking admin store read ran on the event loop")

    monkeypatch.setattr(KnowledgeRepository, method_name, store_read)
    client = TestClient(app, raise_server_exceptions=False)

    response = client.get(path)

    assert response.status_code == 200
    assert response.json()["items"] == []
