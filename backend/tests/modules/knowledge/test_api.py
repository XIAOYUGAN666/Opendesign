import importlib
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.app import app
from app.modules.knowledge.models import KnowledgeSourceCreate, SourceType
from app.modules.knowledge.storage.repository import KnowledgeRepository


def settings_for(tmp_path):
    return SimpleNamespace(
        admin_db_path=tmp_path / "admin.sqlite",
        knowledge_storage_root=tmp_path / "knowledge-files",
        knowledge_vectorstore_path=tmp_path / "knowledge-vector",
        knowledge_embedding_model="text-embedding-3-small",
    )


def test_admin_api_adds_urls_and_lists_sources(monkeypatch, tmp_path):
    router_module = importlib.import_module("app.modules.knowledge.api.router")

    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)

    response = client.post(
        "/api/admin/knowledge/urls",
        json={"urls": ["https://example.com/a", "https://example.com/b"], "parse_now": False},
    )

    assert response.status_code == 200
    assert response.json()["summary"]["url"] == 2
    sources = client.get("/api/admin/knowledge/sources").json()["items"]
    assert [item["source_type"] for item in sources] == ["url", "url"]


def test_admin_api_reports_empty_knowledge_status(monkeypatch, tmp_path):
    router_module = importlib.import_module("app.modules.knowledge.api.router")

    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)

    response = client.get("/api/admin/knowledge/status")

    assert response.status_code == 200
    assert response.json() == {
        "status": "no_index",
        "enabled_source_count": 0,
        "indexed_source_count": 0,
        "chunk_count": 0,
        "last_indexed_at": None,
        "latest_job": None,
        "error": None,
    }


def test_admin_api_imports_local_file_paths(monkeypatch, tmp_path):
    router_module = importlib.import_module("app.modules.knowledge.api.router")

    file_path = tmp_path / "guide.md"
    file_path.write_text("hello", encoding="utf-8")
    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)

    response = client.post(
        "/api/admin/knowledge/files/import-paths",
        json={"paths": [str(file_path)], "parse_now": False},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["file"] == 1
    assert body["items"][0]["display_name"] == "guide.md"


def test_admin_api_registers_directory_and_discovers_supported_files(monkeypatch, tmp_path):
    router_module = importlib.import_module("app.modules.knowledge.api.router")

    directory = tmp_path / "docs"
    directory.mkdir()
    (directory / "guide.md").write_text("hello", encoding="utf-8")
    (directory / "image.png").write_bytes(b"png")
    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)

    response = client.post(
        "/api/admin/knowledge/directories",
        json={"path": str(directory), "parse_now": False},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["directory"] == 1
    assert body["summary"]["file"] == 1
    assert {item["source_type"] for item in body["items"]} == {"directory", "file"}


def test_admin_api_accepts_multipart_file_upload(monkeypatch, tmp_path):
    router_module = importlib.import_module("app.modules.knowledge.api.router")

    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)

    response = client.post(
        "/api/admin/knowledge/files/upload",
        files={"files": ("guide.md", b"# title\ncontent", "text/markdown")},
        data={"parse_now": "false"},
    )

    assert response.status_code == 200
    assert response.json()["summary"]["file"] == 1


def test_parse_source_endpoint_creates_job(monkeypatch, tmp_path):
    router_module = importlib.import_module("app.modules.knowledge.api.router")

    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    monkeypatch.setattr(
        router_module,
        "knowledge_vector_index",
        lambda: SimpleNamespace(upsert_chunks=lambda chunks: None, delete_chunks=lambda ids: None),
        raising=False,
    )
    client = TestClient(app)
    file_path = tmp_path / "guide.md"
    file_path.write_text("hello", encoding="utf-8")
    created = client.post(
        "/api/admin/knowledge/files/import-paths",
        json={"paths": [str(file_path)], "parse_now": False},
    ).json()["items"][0]

    response = client.post(f"/api/admin/knowledge/sources/{created['id']}/parse")

    assert response.status_code == 200
    assert response.json()["job"]["job_type"] == "parse"


def test_parse_source_records_vector_setup_failure_without_failing_request(
    monkeypatch,
    tmp_path,
):
    router_module = importlib.import_module("app.modules.knowledge.api.router")

    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))

    def fail_vector_setup():
        raise RuntimeError("缺少嵌入模型配置")

    monkeypatch.setattr(
        router_module,
        "knowledge_vector_index",
        fail_vector_setup,
        raising=False,
    )
    client = TestClient(app)
    file_path = tmp_path / "guide.md"
    file_path.write_text("hello", encoding="utf-8")
    created = client.post(
        "/api/admin/knowledge/files/import-paths",
        json={"paths": [str(file_path)], "parse_now": False},
    ).json()["items"][0]

    response = client.post(f"/api/admin/knowledge/sources/{created['id']}/parse")

    assert response.status_code == 200
    jobs = client.get("/api/admin/knowledge/jobs").json()["items"]
    assert jobs[0]["status"] == "failed"
    assert jobs[0]["error_message"] == "解析失败"
    assert "缺少嵌入模型配置" in jobs[0]["error_detail"]


def test_delete_source_removes_vector_chunks(monkeypatch, tmp_path):
    router_module = importlib.import_module("app.modules.knowledge.api.router")
    settings = settings_for(tmp_path)
    monkeypatch.setattr(router_module, "SETTINGS", settings)
    repo = KnowledgeRepository(settings.admin_db_path)
    source = repo.create_source(
        KnowledgeSourceCreate(
            source_type=SourceType.FILE,
            uri="file:///guide.md",
            display_name="guide.md",
        )
    )
    document = repo.upsert_document(
        source_id=source.id,
        uri=source.uri,
        file_name="guide.md",
        mime_type="text/markdown",
        content_hash="document-hash",
        size_bytes=20,
        metadata={},
    )
    chunk = repo.replace_document_chunks(
        document_id=document.id,
        source_id=source.id,
        chunks=[
            {
                "chunk_index": 0,
                "content": "需要清理的向量分块",
                "content_hash": "chunk-hash",
                "metadata": {},
            }
        ],
    )[0]
    deleted_ids = []
    monkeypatch.setattr(
        router_module,
        "knowledge_vector_index",
        lambda: SimpleNamespace(
            upsert_chunks=lambda chunks: None,
            delete_chunks=lambda ids: deleted_ids.extend(ids),
        ),
        raising=False,
    )
    client = TestClient(app)

    response = client.delete(f"/api/admin/knowledge/sources/{source.id}")

    assert response.status_code == 200
    assert deleted_ids == [chunk.id]
    assert repo.list_chunks(source.id) == []


def test_retrieval_test_endpoint_returns_hits(monkeypatch, tmp_path):
    router_module = importlib.import_module("app.modules.knowledge.api.router")

    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)
    client.post(
        "/api/admin/knowledge/urls",
        json={"urls": ["https://example.com"], "parse_now": False},
    )

    def fake_search(query, *, top_k, vector_weight, similarity_threshold, source_ids=None):
        return {
            "query": query,
            "hits": [
                {
                    "chunk_id": "chunk-1",
                    "content": "命中的内容",
                    "citation": "https://example.com",
                    "keyword_score": 0.8,
                    "vector_score": 0.4,
                    "combined_score": 0.68,
                }
            ],
        }

    monkeypatch.setattr(router_module, "run_retrieval_test", fake_search)
    response = client.post("/api/admin/knowledge/retrieval-test", json={"query": "内容"})

    assert response.status_code == 200
    assert response.json()["hits"][0]["citation"] == "https://example.com"
