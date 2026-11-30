from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import SecretStr

from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.enums import KnowledgeErrorCategory, SourceKind
from src.modules.knowledge.ingestion.sources.url import (
    HttpHop,
    UrlSourceError,
    UrlSourceRouter,
)


@dataclass
class FakeResolver:
    answers: dict[str, tuple[str, ...]]
    calls: list[tuple[str, int]] = field(default_factory=list)

    async def resolve(self, host: str, port: int) -> tuple[str, ...]:
        self.calls.append((host, port))
        return self.answers.get(host, ())


@dataclass
class FakeResponse:
    hop: HttpHop
    chunks: tuple[bytes, ...] = ()
    closed: bool = False

    async def iter_bytes(self) -> AsyncIterator[bytes]:
        for chunk in self.chunks:
            yield chunk

    async def close(self) -> None:
        self.closed = True


@dataclass
class FakeTransport:
    responses: list[FakeResponse]
    calls: list[tuple[str, tuple[str, ...]]] = field(default_factory=list)

    async def open(self, url: SecretStr, approved_addresses: tuple[str, ...]) -> FakeResponse:
        self.calls.append((url.get_secret_value(), approved_addresses))
        return self.responses.pop(0)


@pytest.mark.asyncio
async def test_preflight_canonicalizes_idna_and_redacts_query_from_display() -> None:
    resolver = FakeResolver({"xn--fsqu00a.example": ("93.184.216.34",)})
    router = UrlSourceRouter(resolver=resolver)
    result = await router.preflight(SecretStr("https://例子.example:443/a%20b?q=private"))
    assert result.canonical_url.get_secret_value() == (
        "https://xn--fsqu00a.example/a%20b?q=private"
    )
    assert result.display_url == "https://xn--fsqu00a.example/a%20b"
    assert len(result.identity_sha256) == 64
    assert result.approved_addresses == ("93.184.216.34",)
    assert "private" not in repr(result)
    assert resolver.calls == [("xn--fsqu00a.example", 443)]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/a.pdf",
        "https://user:secret@example.com/a.pdf",
        "https://example.com:444/a.pdf",
        "https://example.com/a.pdf#fragment",
        "https://127.0.0.1/a.pdf",
        "https://[::1]/a.pdf",
        "https://localhost/a.pdf",
        "file:///private/a.pdf",
        "data:text/plain,secret",
        "https://example.com/a.pdf extra",
    ],
)
async def test_preflight_rejects_non_public_url_shapes_without_echo(url: str) -> None:
    router = UrlSourceRouter(resolver=FakeResolver({"example.com": ("93.184.216.34",)}))
    with pytest.raises(UrlSourceError) as raised:
        await router.preflight(SecretStr(url))
    assert raised.value.category in {
        KnowledgeErrorCategory.URL_INVALID,
        KnowledgeErrorCategory.URL_NOT_PUBLIC,
    }
    assert url not in repr(raised.value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "addresses",
    [
        ("127.0.0.1",),
        ("10.0.0.1",),
        ("169.254.1.1",),
        ("224.0.0.1",),
        ("192.0.2.1",),
        ("100.64.0.1",),
        ("93.184.216.34", "10.0.0.1"),
        (),
    ],
)
async def test_preflight_rejects_every_non_global_or_mixed_dns_answer(
    addresses: tuple[str, ...],
) -> None:
    router = UrlSourceRouter(resolver=FakeResolver({"example.com": addresses}))
    with pytest.raises(UrlSourceError) as raised:
        await router.preflight(SecretStr("https://example.com/a.pdf?private"))
    assert raised.value.category is KnowledgeErrorCategory.URL_NOT_PUBLIC
    assert "private" not in repr(raised.value)


@pytest.mark.asyncio
async def test_direct_download_revalidates_redirect_and_stages_verified_bytes(
    tmp_path: Path,
) -> None:
    resolver = FakeResolver(
        {
            "example.com": ("93.184.216.34",),
            "cdn.example": ("1.1.1.1",),
        }
    )
    first = FakeResponse(HttpHop(302, {"location": "https://cdn.example/final.pdf"}))
    second = FakeResponse(
        HttpHop(200, {"content-type": "application/pdf"}),
        (b"%PDF-1.7\n", b"payload"),
    )
    transport = FakeTransport([first, second])
    router = UrlSourceRouter(
        resolver=resolver,
        transport=transport,
        store=ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024),
    )
    prepared = await router.prepare(SecretStr("https://example.com/start.pdf?q=private"), uuid4())
    assert prepared.source_kind == SourceKind.DIRECT_FILE_URL
    assert prepared.staged.sha256
    assert prepared.display_url == "https://cdn.example/final.pdf"
    assert "private" not in repr(prepared)
    assert resolver.calls == [("example.com", 443), ("cdn.example", 443)]
    assert transport.calls == [
        ("https://example.com/start.pdf?q=private", ("93.184.216.34",)),
        ("https://cdn.example/final.pdf", ("1.1.1.1",)),
    ]
    assert first.closed and second.closed


@pytest.mark.asyncio
async def test_web_page_has_one_verified_source_snapshot(tmp_path: Path) -> None:
    html = b"<html><body>Page evidence</body></html>"
    response = FakeResponse(HttpHop(200, {"content-type": "text/html"}), (html,))
    router = UrlSourceRouter(
        resolver=FakeResolver({"example.com": ("93.184.216.34",)}),
        transport=FakeTransport([response]),
        store=ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024),
    )
    prepared = await router.prepare(SecretStr("https://example.com/page?q=private"), uuid4())
    assert prepared.source_kind == SourceKind.WEB_PAGE
    assert prepared.staged.path.read_bytes() == html
    assert prepared.staged.suffix == ".html"
    assert prepared.display_url == "https://example.com/page"
    assert "private" not in repr(prepared)


@pytest.mark.asyncio
async def test_download_stream_limit_and_redirect_limit_fail_closed(tmp_path: Path) -> None:
    store = ArtifactStore(tmp_path / "knowledge", max_source_bytes=12)
    oversized = UrlSourceRouter(
        resolver=FakeResolver({"example.com": ("93.184.216.34",)}),
        transport=FakeTransport(
            [
                FakeResponse(
                    HttpHop(200, {"content-type": "application/pdf", "content-length": "2"}),
                    (b"%PDF-1.7\n", b"too-large"),
                )
            ]
        ),
        store=store,
    )
    with pytest.raises(UrlSourceError) as too_large:
        await oversized.prepare(SecretStr("https://example.com/a.pdf"), uuid4())
    assert too_large.value.category is KnowledgeErrorCategory.URL_DOWNLOAD_TOO_LARGE

    redirects = [
        FakeResponse(HttpHop(302, {"location": f"https://example.com/{index}.pdf"}))
        for index in range(4)
    ]
    looping = UrlSourceRouter(
        resolver=FakeResolver({"example.com": ("93.184.216.34",)}),
        transport=FakeTransport(redirects),
        store=store,
    )
    with pytest.raises(UrlSourceError) as rejected:
        await looping.prepare(SecretStr("https://example.com/start.pdf"), uuid4())
    assert rejected.value.category is KnowledgeErrorCategory.URL_REDIRECT_REJECTED
