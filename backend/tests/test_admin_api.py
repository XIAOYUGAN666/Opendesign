from __future__ import annotations

from pathlib import Path

from backend.main import app
from fastapi.testclient import TestClient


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
