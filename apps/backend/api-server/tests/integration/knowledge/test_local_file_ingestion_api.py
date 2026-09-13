from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from alembic import command
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import create_app
from tests.integration.knowledge.test_knowledge_catalog_api import (
    HEADERS,
    _clear,
    _config,
    _settings,
)

TAURI_HEADERS = {"authorization": "Bearer tauri-token-for-integration-tests"}


def _request(path: Path, key: str | None = None) -> dict[str, object]:
    return {
        "idempotencyKey": key or str(uuid4()),
        "files": [{"ordinal": 0, "selectedPath": str(path)}],
    }


def _data_dir(tmp_path: Path) -> Path:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    return data_dir


def _valid_pdf(path: Path, marker: str) -> Path:
    writer = PdfWriter()
    writer.add_blank_page(width=10, height=10)
    writer.add_metadata({"/FixtureMarker": marker})
    with path.open("wb") as target:
        writer.write(target)
    return path


def test_local_intake_is_tauri_only_staged_and_idempotent(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    source = tmp_path / "private-parent" / "code.pdf"
    source.parent.mkdir()
    _valid_pdf(source, "content")
    app = create_app(_settings(postgres_url, _data_dir(tmp_path)))
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Codes"}
        ).json()
        route = f"/api/internal/v1/knowledge-bases/{base['id']}/ingestions"
        payload = _request(source)
        assert client.post(route, headers=HEADERS, json=payload).status_code == 403
        assert (
            client.post(
                route,
                headers={"authorization": "Bearer agent-token-for-integration-tests"},
                json=payload,
            ).status_code
            == 403
        )
        assert client.post(route, json=payload).status_code == 401
        assert (
            client.post(
                route,
                headers={"authorization": "Bearer wrong-token"},
                json=payload,
            ).status_code
            == 401
        )
        accepted = client.post(route, headers=TAURI_HEADERS, json=payload)
        assert accepted.status_code == 200
        item = accepted.json()[0]
        assert item["stage"] == "source_prepared"
        assert item["displayName"] == "code.pdf"
        assert str(source) not in accepted.text
        source.unlink()
        retry = client.post(route, headers=TAURI_HEADERS, json=payload)
        assert retry.status_code == 200
        assert retry.json() == accepted.json()
        assert route not in client.get("/openapi.json").text


def test_per_file_failure_does_not_rollback_good_sibling(postgres_url: str, tmp_path: Path) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    good = tmp_path / "good.pdf"
    bad = tmp_path / "bad.pdf"
    _valid_pdf(good, "good")
    bad.write_bytes(b"wrong")
    app = create_app(_settings(postgres_url, _data_dir(tmp_path)))
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Mixed"}
        ).json()
        response = client.post(
            f"/api/internal/v1/knowledge-bases/{base['id']}/ingestions",
            headers=TAURI_HEADERS,
            json={
                "idempotencyKey": str(uuid4()),
                "files": [
                    {"ordinal": 0, "selectedPath": str(good)},
                    {"ordinal": 1, "selectedPath": str(bad)},
                ],
            },
        )
        assert response.status_code == 200
        assert [item["stage"] for item in response.json()] == [
            "source_prepared",
            "terminal_failed",
        ]
        assert response.json()[1]["errorCategory"] == "unsupported_file_type"
        assert str(tmp_path) not in response.text


def test_hash_dedup_versioning_and_cross_base_ownership(postgres_url: str, tmp_path: Path) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    original = tmp_path / "original.pdf"
    renamed = tmp_path / "renamed.pdf"
    _valid_pdf(original, "same")
    renamed.write_bytes(original.read_bytes())
    app = create_app(_settings(postgres_url, _data_dir(tmp_path)))
    with TestClient(app) as client:
        left = client.post("/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Left"}).json()
        right = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Right"}
        ).json()
        left_route = f"/api/internal/v1/knowledge-bases/{left['id']}/ingestions"
        first = client.post(left_route, headers=TAURI_HEADERS, json=_request(original)).json()[0]
        same_name = client.post(left_route, headers=TAURI_HEADERS, json=_request(original)).json()[
            0
        ]
        assert same_name["stage"] == "duplicate"
        assert same_name["documentId"] == first["documentId"]

        engine = create_engine(postgres_url)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE knowledge_document_versions SET publish_state='published', "
                    "published_at=CURRENT_TIMESTAMP WHERE document_id=:document_id"
                ),
                {"document_id": first["documentId"]},
            )
        engine.dispose()
        _valid_pdf(original, "changed")
        changed = client.post(left_route, headers=TAURI_HEADERS, json=_request(original)).json()[0]
        assert changed["stage"] == "source_prepared"

        renamed_result = client.post(
            left_route, headers=TAURI_HEADERS, json=_request(renamed)
        ).json()[0]
        assert renamed_result["stage"] == "duplicate"
        assert renamed_result["documentId"] == first["documentId"]

        versions = client.get(
            f"/api/v1/knowledge-bases/{left['id']}/documents/{first['documentId']}/versions",
            headers=HEADERS,
        ).json()
        assert [item["versionNumber"] for item in versions] == [2, 1]

        independent = client.post(
            f"/api/internal/v1/knowledge-bases/{right['id']}/ingestions",
            headers=TAURI_HEADERS,
            json=_request(renamed),
        ).json()[0]
        assert independent["stage"] == "source_prepared"
        assert independent["documentId"] != first["documentId"]


def test_startup_quarantines_only_stale_staging_without_database_owner(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    data_dir = _data_dir(tmp_path)
    source = tmp_path / "owned.pdf"
    _valid_pdf(source, "owned")
    app = create_app(_settings(postgres_url, data_dir))
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Recovery"}
        ).json()
        accepted = client.post(
            f"/api/internal/v1/knowledge-bases/{base['id']}/ingestions",
            headers=TAURI_HEADERS,
            json=_request(source),
        ).json()[0]

    staging = data_dir / "knowledge" / "staging"
    owned_root = staging / accepted["id"]
    unowned_id = uuid4()
    unowned_root = staging / str(unowned_id)
    owned_root.mkdir()
    unowned_root.mkdir()
    old = (datetime.now(UTC) - timedelta(days=2)).timestamp()
    os.utime(owned_root, (old, old))
    os.utime(unowned_root, (old, old))

    restarted = create_app(_settings(postgres_url, data_dir))
    with TestClient(restarted):
        pass

    assert owned_root.is_dir()
    assert not unowned_root.exists()
    quarantine = data_dir / "knowledge" / "quarantine"
    assert len(list(quarantine.glob(f"staging-{unowned_id}-*"))) == 1
