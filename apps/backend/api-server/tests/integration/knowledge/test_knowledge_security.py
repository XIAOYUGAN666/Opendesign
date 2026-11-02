from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient

from src.infrastructure.app_factory import create_app
from tests.integration.knowledge.test_knowledge_catalog_api import HEADERS, _config, _settings


def test_reset_rejects_production_and_linked_roots(tmp_path: Path) -> None:
    script = Path(__file__).resolve().parents[3] / "scripts/reset_knowledge_dev_data.py"
    spec = importlib.util.spec_from_file_location("knowledge_reset_guard_test", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    root = tmp_path / "knowledge"
    root.mkdir()
    settings = SimpleNamespace(
        api_server_environment="production", api_server_data_dir=str(tmp_path)
    )
    with pytest.raises(ValueError, match="development"):
        module._verified_root(settings)
    settings.api_server_environment = "development"
    outside = tmp_path / "outside"
    outside.mkdir()
    sentinel = outside / "source.txt"
    sentinel.write_text("keep")
    link = root / "artifacts"
    if os.name == "nt":
        import _winapi

        _winapi.CreateJunction(str(outside), str(link))
    else:
        link.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="linked"):
        module._verified_root(settings)
    assert sentinel.read_text() == "keep"


def test_reset_only_knowledge_and_preserves_workspace_attachment_sentinels(
    postgres_url: str, tmp_path: Path, monkeypatch
) -> None:
    from sqlalchemy import create_engine, text

    script = Path(__file__).resolve().parents[3] / "scripts/reset_knowledge_dev_data.py"
    assert script.is_file(), "scoped reset tool is missing"
    spec = importlib.util.spec_from_file_location("knowledge_reset_test", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    command.upgrade(_config(postgres_url), "head")
    base_id = uuid4()
    engine = create_engine(postgres_url)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE reset_unrelated_sentinel (value text)"))
        connection.execute(text("INSERT INTO reset_unrelated_sentinel VALUES ('preserved')"))
        connection.execute(
            text("INSERT INTO knowledge_bases (id,name) VALUES (:id,'test corpus')"),
            {"id": base_id},
        )
    root = tmp_path / "knowledge"
    (root / "artifacts" / str(base_id)).mkdir(parents=True)
    (root / "artifacts" / str(base_id) / "synthetic.txt").write_text("test")
    import stat

    (root / "artifacts" / str(base_id) / "synthetic.txt").chmod(stat.S_IREAD)
    from src.modules.knowledge.artifacts.store import _filesystem_path

    deep = root / "artifacts" / str(base_id) / ("long" * 25) / ("long" * 25) / "image.png"
    _filesystem_path(deep.parent).mkdir(parents=True)
    _filesystem_path(deep).write_bytes(b"owned long-path artifact")
    cache = root / "provider-cache" / "fastembed" / "model.bin"
    cache.parent.mkdir(parents=True)
    cache.write_bytes(b"qualified cached model")
    external = tmp_path / "original.txt"
    external.write_text("original")
    attachment = tmp_path / "attachments" / "source.txt"
    attachment.parent.mkdir()
    attachment.write_text("attachment")

    class VectorDouble:
        exists = True
        fail_once = True

        def collection_exists(self, name):
            assert name == "knowledge"
            return self.exists

        def scroll(self, **kwargs):
            return [SimpleNamespace(payload={"knowledge_base_id": str(base_id)})], None

        def delete_collection(self, name):
            assert name == "knowledge"
            if self.fail_once:
                self.fail_once = False
                return False
            self.exists = False
            return True

        def close(self):
            pass

    vector = VectorDouble()
    monkeypatch.setattr(module, "QdrantClient", lambda **kwargs: vector)
    settings = _settings(postgres_url, tmp_path)
    report = module.reset_knowledge_dev_data(settings, execute=False)
    assert report.executed is False
    assert vector.exists and external.read_text() == "original"
    with pytest.raises(RuntimeError, match="not confirmed"):
        module.reset_knowledge_dev_data(settings, execute=True)
    assert vector.exists and (root / "artifacts" / str(base_id) / "synthetic.txt").is_file()
    report = module.reset_knowledge_dev_data(settings, execute=True)
    assert report.executed is True
    assert not vector.exists and [child.name for child in root.iterdir()] == ["provider-cache"]
    assert cache.read_bytes() == b"qualified cached model"
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM knowledge_bases")).scalar() == 0
        assert (
            connection.execute(text("SELECT value FROM reset_unrelated_sentinel")).scalar()
            == "preserved"
        )
    assert external.read_text() == "original"
    assert attachment.read_text() == "attachment"
    assert not list(tmp_path.rglob("*.bak"))
    assert not list(tmp_path.rglob("*.zip"))
    repeated = module.reset_knowledge_dev_data(settings, execute=True)
    assert repeated.executed and all(count == 0 for count in repeated.rows.values())
    assert repeated.artifact_file_count == 0
    engine.dispose()


def test_knowledge_routes_require_public_bearer_and_openapi_is_safe(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        assert client.get("/api/v1/knowledge-bases").status_code == 401
        assert (
            client.get(
                "/api/v1/knowledge-bases",
                headers={"authorization": "Bearer tauri-token-for-integration-tests"},
            ).status_code
            == 403
        )
        policy = client.get(
            "/api/v1/knowledge-ingestion-policy",
            headers={"authorization": "Bearer public-token-for-integration-tests"},
        )
        assert policy.status_code == 200
        assert policy.json()["acceptedExtensions"] == sorted(policy.json()["acceptedExtensions"])
        assert (
            client.get(
                "/api/v1/knowledge-ingestion-policy",
                headers={**HEADERS, "host": "evil.example"},
            ).status_code
            == 400
        )
        preflight = client.options(
            "/api/v1/knowledge-bases",
            headers={
                "origin": "http://localhost:3000",
                "access-control-request-method": "GET",
            },
        )
        assert preflight.headers["access-control-allow-origin"] == "http://localhost:3000"
        openapi = client.get("/openapi.json").text
    for forbidden in (
        "fullSourceUrlPrivate",
        "artifactRoot",
        "providerRequestIds",
        "selectedPath",
        "qdrantPayload",
        "pointIds",
        "vectors",
        "token=private",
    ):
        assert forbidden not in openapi
    knowledge_paths = {
        path: methods
        for path, methods in client.app.openapi()["paths"].items()
        if "/knowledge-" in path
    }
    assert sum("delete" in methods for methods in knowledge_paths.values()) == 2
