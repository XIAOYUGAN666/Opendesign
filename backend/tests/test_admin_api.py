from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import backend.main
from backend.main import app
from fastapi.testclient import TestClient

from app.knowledge.indexer import _rebuild_dlubal_index_sync
from app.knowledge.models import KnowledgeSource
from app.knowledge.store import KnowledgeAdminStore


def SETTINGS_WITH_ADMIN_DB(db_path: Path) -> SimpleNamespace:
    return SimpleNamespace(
        admin_db_path=db_path,
        dlubal_knowledge_root=db_path.parent / "knowledge",
        dlubal_vectorstore_path=db_path.parent / "vectorstore",
        embedding_model="text-embedding-3-small",
        rfem_mcp_url="http://127.0.0.1:8000/mcp",
    )


def test_admin_knowledge_status_reports_no_sources_and_ready(monkeypatch, tmp_path: Path):
    db_path = tmp_path / "admin.db"
    monkeypatch.setattr(backend.main, "SETTINGS", SETTINGS_WITH_ADMIN_DB(db_path))
    store = KnowledgeAdminStore(db_path)
    client = TestClient(app)

    response = client.get("/api/admin/knowledge/status")

    assert response.status_code == 200
    assert response.json()["status"] == "no_sources"

    store.upsert_sources(
        [
            KnowledgeSource(
                id="rfem-manual",
                type="pdf",
                path_or_url=str(tmp_path / "RFEM6用户手册.pdf"),
                title="RFEM 6 用户手册",
                category="manual",
                enabled=True,
                status="indexed",
                content_hash="hash",
                chunk_count=3,
                last_indexed_at="2026-05-28T08:30:00+00:00",
            )
        ]
    )
    job = store.create_index_job("rebuild")
    store.update_index_job(job.id, status="completed", progress=1.0, finished=True)

    response = client.get("/api/admin/knowledge/status")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["enabled_source_count"] == 1
    assert body["indexed_source_count"] == 1
    assert body["chunk_count"] == 3
    assert body["last_indexed_at"] == "2026-05-28T08:30:00+00:00"
    assert body["latest_job"]["status"] == "completed"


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
        SimpleNamespace(PyPDFLoader=FakeLoader),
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
    assert stored_source["status"] == "registered"
    assert stored_source["chunk_count"] == 0
    assert stored_source["last_indexed_at"] is None


def test_admin_api_exposes_knowledge_and_rfem_management(monkeypatch, tmp_path: Path):
    root = tmp_path / "knowledge"
    root.mkdir()
    (root / "RFEM6用户手册.pdf").write_bytes(b"%PDF-1.4 test")
    monkeypatch.setenv("DLUBAL_KNOWLEDGE_ROOT", str(root))

    client = TestClient(app)

    scan_response = client.post("/api/admin/knowledge/sources/scan")
    assert scan_response.status_code == 200
    assert scan_response.json()["summary"]["pdf"] == 1

    sources_response = client.get("/api/admin/knowledge/sources")
    assert sources_response.status_code == 200
    assert sources_response.json()["items"][0]["type"] == "pdf"

    rfem_response = client.get("/api/admin/mcp/rfem")
    assert rfem_response.status_code == 200
    assert rfem_response.json()["url"] == "http://127.0.0.1:8000/mcp"
