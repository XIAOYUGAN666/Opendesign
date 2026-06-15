import importlib
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.app import app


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
