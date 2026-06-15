from __future__ import annotations

import asyncio
import importlib
import json
import sqlite3
import sys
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
from app.modules.knowledge.indexer import _rebuild_dlubal_index_sync
from app.modules.knowledge.models import KnowledgeSource
from app.modules.knowledge.storage.repository import KnowledgeRepository
from app.modules.knowledge.store import KnowledgeAdminStore


def _project_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "langgraph.json").is_file():
            return parent
    raise AssertionError("Could not locate project root")


def SETTINGS_WITH_ADMIN_DB(db_path: Path) -> SimpleNamespace:
    return SimpleNamespace(
        admin_db_path=db_path,
        knowledge_storage_root=db_path.parent / "knowledge-files",
        knowledge_vectorstore_path=db_path.parent / "knowledge-vectorstore",
        knowledge_embedding_model="text-embedding-3-small",
        dlubal_knowledge_root=db_path.parent / "knowledge",
        dlubal_vectorstore_path=db_path.parent / "vectorstore",
        embedding_model="text-embedding-3-small",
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


def test_models_router_is_not_exposed(monkeypatch):
    client = TestClient(app)

    response = client.get("/api/models")

    assert response.status_code == 404


def test_admin_knowledge_sources_start_empty_and_accept_url(monkeypatch, tmp_path: Path):
    db_path = tmp_path / "admin.db"
    knowledge_router = importlib.import_module("app.modules.knowledge.api.router")
    monkeypatch.setattr(knowledge_router, "SETTINGS", SETTINGS_WITH_ADMIN_DB(db_path))
    client = TestClient(app)

    response = client.get("/api/admin/knowledge/sources")

    assert response.status_code == 200
    assert response.json() == {"items": []}

    create_response = client.post(
        "/api/admin/knowledge/urls",
        json={"urls": ["https://example.com/中文资料"], "parse_now": False},
    )

    assert create_response.status_code == 200
    body = create_response.json()
    assert body["summary"] == {"file": 0, "directory": 0, "url": 1}
    assert body["items"][0]["source_type"] == "url"
    assert body["items"][0]["display_name"] == "https://example.com/中文资料"

    response = client.get("/api/admin/knowledge/sources")

    assert response.status_code == 200
    assert response.json()["items"][0]["uri"] == "https://example.com/中文资料"


def test_admin_store_replace_sources_preserves_index_metadata_for_unchanged_sources(
    tmp_path: Path,
):
    db_path = tmp_path / "admin.db"
    store = KnowledgeAdminStore(db_path)
    source = KnowledgeSource(
        id="rfem-manual",
        type="pdf",
        path_or_url=str(tmp_path / "RFEM6用户手册.pdf"),
        title="RFEM 6 用户手册",
        category="manual",
        status="indexed",
        content_hash="hash",
        chunk_count=5,
        last_indexed_at="2026-05-28T08:30:00+00:00",
        error="old warning",
    )
    store.upsert_sources([source])

    store.replace_sources(
        [
            KnowledgeSource(
                id=source.id,
                type=source.type,
                path_or_url=source.path_or_url,
                title=source.title,
                category=source.category,
                content_hash=source.content_hash,
            )
        ]
    )

    stored = store.list_sources()[0]
    assert stored["status"] == "indexed"
    assert stored["chunk_count"] == 5
    assert stored["last_indexed_at"] == "2026-05-28T08:30:00+00:00"
    assert stored["error"] == "old warning"

    store.replace_sources(
        [
            KnowledgeSource(
                id=source.id,
                type=source.type,
                path_or_url=source.path_or_url,
                title=source.title,
                category=source.category,
                content_hash="changed",
            )
        ]
    )

    stored = store.list_sources()[0]
    assert stored["status"] == "registered"
    assert stored["chunk_count"] == 0
    assert stored["last_indexed_at"] is None
    assert stored["error"] is None


def test_admin_store_replace_sources_marks_remaining_index_stale_when_source_removed(
    tmp_path: Path,
):
    db_path = tmp_path / "admin.db"
    store = KnowledgeAdminStore(db_path)
    first = KnowledgeSource(
        id="rfem-manual",
        type="pdf",
        path_or_url=str(tmp_path / "RFEM6用户手册.pdf"),
        title="RFEM 6 用户手册",
        category="manual",
        status="indexed",
        content_hash="hash-1",
        chunk_count=5,
        last_indexed_at="2026-05-28T08:30:00+00:00",
    )
    second = KnowledgeSource(
        id="rfem-guide",
        type="pdf",
        path_or_url=str(tmp_path / "RFEM6指南.pdf"),
        title="RFEM 6 指南",
        category="manual",
        status="indexed",
        content_hash="hash-2",
        chunk_count=7,
        last_indexed_at="2026-05-28T08:35:00+00:00",
    )
    store.upsert_sources([first, second])

    store.replace_sources(
        [
            KnowledgeSource(
                id=first.id,
                type=first.type,
                path_or_url=first.path_or_url,
                title=first.title,
                category=first.category,
                content_hash=first.content_hash,
            )
        ]
    )

    stored = store.list_sources()[0]
    status = store.get_knowledge_status()
    assert stored["status"] == "stale"
    assert stored["chunk_count"] == 5
    assert stored["last_indexed_at"] == "2026-05-28T08:30:00+00:00"
    assert status["status"] == "stale"
    assert status["chunk_count"] == 5


def test_admin_store_replace_sources_marks_existing_index_stale_when_source_added(
    tmp_path: Path,
):
    db_path = tmp_path / "admin.db"
    store = KnowledgeAdminStore(db_path)
    source = KnowledgeSource(
        id="rfem-manual",
        type="pdf",
        path_or_url=str(tmp_path / "RFEM6用户手册.pdf"),
        title="RFEM 6 用户手册",
        category="manual",
        status="indexed",
        content_hash="hash-1",
        chunk_count=5,
        last_indexed_at="2026-05-28T08:30:00+00:00",
    )
    store.upsert_sources([source])

    store.replace_sources(
        [
            KnowledgeSource(
                id=source.id,
                type=source.type,
                path_or_url=source.path_or_url,
                title=source.title,
                category=source.category,
                content_hash=source.content_hash,
            ),
            KnowledgeSource(
                id="rfem-guide",
                type="pdf",
                path_or_url=str(tmp_path / "RFEM6指南.pdf"),
                title="RFEM 6 指南",
                category="manual",
                content_hash="hash-2",
            ),
        ]
    )

    stored_sources = {source["id"]: source for source in store.list_sources()}
    status = store.get_knowledge_status()
    assert stored_sources["rfem-manual"]["status"] == "stale"
    assert stored_sources["rfem-manual"]["chunk_count"] == 5
    assert stored_sources["rfem-manual"]["last_indexed_at"] == "2026-05-28T08:30:00+00:00"
    assert stored_sources["rfem-guide"]["status"] == "registered"
    assert stored_sources["rfem-guide"]["chunk_count"] == 0
    assert status["status"] == "stale"


def test_dlubal_indexer_marks_job_failed_when_vectorstore_write_fails(
    monkeypatch,
    tmp_path: Path,
):
    db_path = tmp_path / "admin.db"
    store = KnowledgeAdminStore(db_path)
    store.upsert_sources(
        [
            KnowledgeSource(
                id="rfem-manual",
                type="pdf",
                path_or_url=str(tmp_path / "RFEM6用户手册.pdf"),
                title="RFEM 6 用户手册",
                category="manual",
                content_hash="hash",
            )
        ]
    )
    job = store.create_index_job("rebuild")

    class FakeDocument:
        def __init__(self) -> None:
            self.metadata: dict[str, object] = {}

    class FakeLoader:
        def __init__(self, path_or_url: str) -> None:
            self.path_or_url = path_or_url

        def load(self) -> list[FakeDocument]:
            return [FakeDocument()]

    class FakeSplitter:
        def __init__(self, **kwargs: object) -> None:
            self.kwargs = kwargs

        def split_documents(self, docs: list[FakeDocument]) -> list[FakeDocument]:
            return docs

    class FakeEmbeddings:
        def __init__(self, model: str) -> None:
            self.model = model

    class FailingChroma:
        def __init__(self, **kwargs: object) -> None:
            self.kwargs = kwargs

        def delete_collection(self) -> None:
            return None

        @classmethod
        def from_documents(cls, **kwargs: object) -> None:
            raise RuntimeError("vectorstore down")

    monkeypatch.setitem(
        sys.modules,
        "langchain_chroma",
        SimpleNamespace(Chroma=FailingChroma),
    )
    monkeypatch.setitem(
        sys.modules,
        "langchain_community.document_loaders",
        SimpleNamespace(PyPDFLoader=FakeLoader, WebBaseLoader=FakeLoader),
    )
    monkeypatch.setitem(
        sys.modules,
        "langchain_openai",
        SimpleNamespace(OpenAIEmbeddings=FakeEmbeddings),
    )
    monkeypatch.setitem(
        sys.modules,
        "langchain_text_splitters",
        SimpleNamespace(RecursiveCharacterTextSplitter=FakeSplitter),
    )

    _rebuild_dlubal_index_sync(
        settings=SETTINGS_WITH_ADMIN_DB(db_path),
        store=store,
        job_id=job.id,
    )

    latest_job = store.list_index_jobs()[0]
    stored_source = store.list_sources()[0]
    assert latest_job["status"] == "failed"
    assert latest_job["progress"] == 1.0
    assert "向量索引写入失败" in latest_job["error"]
    assert "vectorstore down" in latest_job["error"]
    assert stored_source["status"] == "failed"
    assert stored_source["chunk_count"] == 0
    assert stored_source["last_indexed_at"] is None


def test_dlubal_indexer_invalidates_prior_ready_status_when_rebuild_write_fails(
    monkeypatch,
    tmp_path: Path,
):
    db_path = tmp_path / "admin.db"
    store = KnowledgeAdminStore(db_path)
    store.upsert_sources(
        [
            KnowledgeSource(
                id="rfem-manual",
                type="pdf",
                path_or_url=str(tmp_path / "RFEM6用户手册.pdf"),
                title="RFEM 6 用户手册",
                category="manual",
                status="indexed",
                content_hash="hash",
                chunk_count=4,
                last_indexed_at="2026-05-28T08:30:00+00:00",
            )
        ]
    )
    job = store.create_index_job("rebuild")

    class FakeDocument:
        def __init__(self) -> None:
            self.metadata: dict[str, object] = {}

    class FakeLoader:
        def __init__(self, path_or_url: str) -> None:
            self.path_or_url = path_or_url

        def load(self) -> list[FakeDocument]:
            return [FakeDocument()]

    class FakeSplitter:
        def __init__(self, **kwargs: object) -> None:
            self.kwargs = kwargs

        def split_documents(self, docs: list[FakeDocument]) -> list[FakeDocument]:
            return docs

    class FakeEmbeddings:
        def __init__(self, model: str) -> None:
            self.model = model

    class FailingChroma:
        def __init__(self, **kwargs: object) -> None:
            self.kwargs = kwargs

        def delete_collection(self) -> None:
            return None

        @classmethod
        def from_documents(cls, **kwargs: object) -> None:
            raise RuntimeError("vectorstore down")

    monkeypatch.setitem(
        sys.modules,
        "langchain_chroma",
        SimpleNamespace(Chroma=FailingChroma),
    )
    monkeypatch.setitem(
        sys.modules,
        "langchain_community.document_loaders",
        SimpleNamespace(PyPDFLoader=FakeLoader, WebBaseLoader=FakeLoader),
    )
    monkeypatch.setitem(
        sys.modules,
        "langchain_openai",
        SimpleNamespace(OpenAIEmbeddings=FakeEmbeddings),
    )
    monkeypatch.setitem(
        sys.modules,
        "langchain_text_splitters",
        SimpleNamespace(RecursiveCharacterTextSplitter=FakeSplitter),
    )

    _rebuild_dlubal_index_sync(
        settings=SETTINGS_WITH_ADMIN_DB(db_path),
        store=store,
        job_id=job.id,
    )

    latest_job = store.list_index_jobs()[0]
    stored_source = store.list_sources()[0]
    status = store.get_knowledge_status()
    assert latest_job["status"] == "failed"
    assert "向量索引写入失败" in latest_job["error"]
    assert status["status"] != "ready"
    assert stored_source["status"] == "failed"
    assert stored_source["chunk_count"] == 0
    assert stored_source["last_indexed_at"] == "2026-05-28T08:30:00+00:00"


def test_admin_api_imports_local_knowledge_files(monkeypatch, tmp_path: Path):
    db_path = tmp_path / "admin.db"
    file_path = tmp_path / "项目说明.md"
    file_path.write_text("# 项目说明\n中文内容", encoding="utf-8")
    knowledge_router = importlib.import_module("app.modules.knowledge.api.router")
    monkeypatch.setattr(knowledge_router, "SETTINGS", SETTINGS_WITH_ADMIN_DB(db_path))

    client = TestClient(app)

    import_response = client.post(
        "/api/admin/knowledge/files/import-paths",
        json={"paths": [str(file_path)], "parse_now": False},
    )
    assert import_response.status_code == 200
    assert import_response.json()["summary"]["file"] == 1

    sources_response = client.get("/api/admin/knowledge/sources")
    assert sources_response.status_code == 200
    item = sources_response.json()["items"][0]
    assert item["source_type"] == "file"
    assert item["display_name"] == "项目说明.md"
    assert Path(item["uri"]).is_file()


def test_admin_api_imports_user_provided_knowledge_sources(monkeypatch, tmp_path: Path):
    db_path = tmp_path / "admin.db"
    pdf_path = tmp_path / "项目说明.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 test")
    knowledge_router = importlib.import_module("app.modules.knowledge.api.router")
    monkeypatch.setattr(knowledge_router, "SETTINGS", SETTINGS_WITH_ADMIN_DB(db_path))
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

    sources_response = client.get("/api/admin/knowledge/sources")
    assert sources_response.status_code == 200
    items = sources_response.json()["items"]
    assert {item["source_type"] for item in items} == {"file", "url"}
    assert any(
        item["source_type"] == "file" and item["metadata"]["original_path"] == str(pdf_path)
        for item in items
    )
    assert any(item["uri"] == "https://example.com/project-note" for item in items)


def test_thread_capabilities_are_persisted(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        conversations_api, "SETTINGS", SETTINGS_WITH_ADMIN_DB(tmp_path / "admin.db")
    )
    client = TestClient(app)
    thread_id = f"thread-capability-{tmp_path.name}"
    path = f"/api/threads/{thread_id}/capabilities"

    put_response = client.put(
        path,
        json={
            "web_search_enabled": True,
            "dlubal_knowledge_enabled": True,
        },
    )
    get_response = client.get(path)

    assert put_response.status_code == 200
    assert get_response.status_code == 200
    body = get_response.json()
    assert body["web_search_enabled"] is True
    assert body["dlubal_knowledge_enabled"] is True
    assert "rfem_mcp_enabled" not in body


def test_thread_capabilities_schema_uses_current_fields_only(tmp_path: Path):
    db_path = tmp_path / "admin.db"
    store = ThreadCapabilityStore(db_path)

    saved = store.save(
        "thread-current-schema",
        web_search_enabled=True,
        dlubal_knowledge_enabled=True,
    )

    with sqlite3.connect(db_path) as conn:
        columns = {
            row[1] for row in conn.execute("PRAGMA table_info(thread_capabilities)").fetchall()
        }
    assert saved["web_search_enabled"] is True
    assert saved["dlubal_knowledge_enabled"] is True
    assert "rfem_mcp_enabled" not in columns
    assert columns == {
        "thread_id",
        "web_search_enabled",
        "dlubal_knowledge_enabled",
        "updated_at",
    }


def test_thread_capabilities_setup_drops_legacy_rfem_column(tmp_path: Path):
    db_path = tmp_path / "admin.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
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
            ("existing-thread", 1, 1, 0, "2026-06-05T00:00:00+00:00"),
        )

    store = ThreadCapabilityStore(db_path)

    saved = store.save(
        "thread-legacy-schema",
        web_search_enabled=True,
        dlubal_knowledge_enabled=True,
    )

    with sqlite3.connect(db_path) as conn:
        columns = {
            row[1] for row in conn.execute("PRAGMA table_info(thread_capabilities)").fetchall()
        }
        existing = conn.execute(
            """
            SELECT web_search_enabled, dlubal_knowledge_enabled
            FROM thread_capabilities
            WHERE thread_id = ?
            """,
            ("existing-thread",),
        ).fetchone()
    assert saved["web_search_enabled"] is True
    assert saved["dlubal_knowledge_enabled"] is True
    assert "rfem_mcp_enabled" not in saved
    assert "rfem_mcp_enabled" not in columns
    assert existing == (1, 0)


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


def test_admin_api_no_longer_exposes_mcp_admin_routes(monkeypatch):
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
def test_admin_store_reads_are_offloaded_from_event_loop(monkeypatch, path: str, method_name: str):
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
