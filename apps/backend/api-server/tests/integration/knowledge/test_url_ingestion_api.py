from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from alembic import command
from fastapi.testclient import TestClient
from pydantic import SecretStr
from pypdf import PdfWriter
from sqlalchemy import create_engine, text

from src.infrastructure.app_factory import create_app
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.ingestion.sources.url import HttpHop, UrlSourceRouter
from tests.integration.knowledge.test_knowledge_catalog_api import (
    HEADERS,
    _clear,
    _config,
    _settings,
)


@dataclass
class FakeResolver:
    answers: dict[str, tuple[str, ...]]

    async def resolve(self, host: str, port: int) -> tuple[str, ...]:
        del port
        return self.answers.get(host, ())


@dataclass
class FakeResponse:
    hop: HttpHop
    chunks: tuple[bytes, ...] = ()

    async def iter_bytes(self) -> AsyncIterator[bytes]:
        for chunk in self.chunks:
            yield chunk

    async def close(self) -> None:
        return None


@dataclass
class FakeTransport:
    responses: list[FakeResponse]
    calls: list[str] = field(default_factory=list)

    async def open(self, url: SecretStr, approved_addresses: tuple[str, ...]) -> FakeResponse:
        del approved_addresses
        self.calls.append(url.get_secret_value())
        return self.responses.pop(0)


def _pdf_bytes() -> bytes:
    stream = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=10, height=10)
    writer.write(stream)
    return stream.getvalue()


def test_public_url_ingestion_is_safe_and_idempotent(postgres_url: str, tmp_path: Path) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    transport = FakeTransport(
        [FakeResponse(HttpHop(200, {"content-type": "application/pdf"}), (_pdf_bytes(),))]
    )

    def router_factory(store: ArtifactStore) -> UrlSourceRouter:
        return UrlSourceRouter(
            store=store,
            resolver=FakeResolver({"example.com": ("93.184.216.34",)}),
            transport=transport,
        )

    app = create_app(
        _settings(postgres_url, tmp_path),
        knowledge_url_source_router_factory=router_factory,
    )
    with TestClient(app) as client:
        base = client.post("/api/v1/knowledge-bases", headers=HEADERS, json={"name": "URLs"}).json()
        route = f"/api/v1/knowledge-bases/{base['id']}/url-ingestions"
        key = str(uuid4())
        headers = {**HEADERS, "Idempotency-Key": key}
        payload = {"url": "https://example.com/manual.pdf?token=private"}
        accepted = client.post(route, headers=headers, json=payload)
        assert accepted.status_code == 201
        item = accepted.json()
        assert item["sourceKind"] == "direct_file_url"
        assert item["stage"] == "source_prepared"
        assert "private" not in accepted.text
        assert client.post(route, headers=headers, json=payload).json() == item
        document = client.get(
            f"/api/v1/knowledge-bases/{base['id']}/documents/{item['documentId']}",
            headers=HEADERS,
        ).json()
        assert document["displayUrl"] == "https://example.com/manual.pdf"
        assert transport.calls == ["https://example.com/manual.pdf?token=private"]

        assert client.post(route, headers=HEADERS, json=payload).status_code == 422
        assert (
            client.post(
                route,
                headers={**HEADERS, "Idempotency-Key": str(uuid4())},
                json={**payload, "headers": {"Cookie": "secret"}},
            ).status_code
            == 422
        )

    engine = create_engine(postgres_url)
    with engine.connect() as connection:
        private_url, url_hash = connection.execute(
            text(
                "SELECT full_source_url_private, source_url_sha256 "
                "FROM knowledge_ingestion_jobs WHERE id=:id"
            ),
            {"id": item["id"]},
        ).one()
    engine.dispose()
    assert private_url is None
    assert len(url_hash) == 64


def test_web_page_records_external_fetch_intent_without_proxying_body(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    response = FakeResponse(HttpHop(200, {"content-type": "text/html"}), (b"private body",))

    def router_factory(store: ArtifactStore) -> UrlSourceRouter:
        return UrlSourceRouter(
            store=store,
            resolver=FakeResolver({"example.com": ("93.184.216.34",)}),
            transport=FakeTransport([response]),
        )

    app = create_app(
        _settings(postgres_url, tmp_path),
        knowledge_url_source_router_factory=router_factory,
    )
    with TestClient(app) as client:
        base = client.post("/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Web"}).json()
        accepted = client.post(
            f"/api/v1/knowledge-bases/{base['id']}/url-ingestions",
            headers={**HEADERS, "Idempotency-Key": str(uuid4())},
            json={"url": "https://example.com/guide?token=private"},
        )
        assert accepted.status_code == 201
        assert accepted.json()["sourceKind"] == "web_page"
        assert accepted.json()["stage"] == "source_prepared"
        assert "private" not in accepted.text
        assert response.chunks == (b"private body",)

    artifact_text = "".join(
        path.read_text(encoding="utf-8")
        for path in (tmp_path / "knowledge" / "artifacts").rglob("*.json")
    )
    assert "token=private" not in artifact_text


def test_non_public_url_fails_without_echo_or_network_call(
    postgres_url: str, tmp_path: Path
) -> None:
    command.upgrade(_config(postgres_url), "head")
    _clear(postgres_url)
    transport = FakeTransport([])

    def router_factory(store: ArtifactStore) -> UrlSourceRouter:
        return UrlSourceRouter(
            store=store,
            resolver=FakeResolver({"internal.example": ("127.0.0.1",)}),
            transport=transport,
        )

    app = create_app(
        _settings(postgres_url, tmp_path),
        knowledge_url_source_router_factory=router_factory,
    )
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Rejected"}
        ).json()
        response = client.post(
            f"/api/v1/knowledge-bases/{base['id']}/url-ingestions",
            headers={**HEADERS, "Idempotency-Key": str(uuid4())},
            json={"url": "https://internal.example/private?token=private"},
        )
    assert response.status_code == 201
    assert response.json()["stage"] == "terminal_failed"
    assert response.json()["errorCategory"] == "url_not_public"
    assert "internal.example" not in response.text
    assert "private" not in response.text
    assert transport.calls == []
