from __future__ import annotations

import asyncio
import hashlib
import socket
from collections.abc import AsyncIterator
from dataclasses import dataclass, replace
from email.message import Message
from ipaddress import ip_address
from pathlib import Path
from typing import Protocol
from urllib.parse import SplitResult, unquote, urljoin, urlsplit, urlunsplit
from uuid import UUID

import aiohttp
from aiohttp.abc import AbstractResolver, ResolveResult
from pydantic import SecretStr

from src.modules.knowledge.artifacts.store import ArtifactStore, ArtifactStoreError, StagedSource
from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.ingestion.sources.local_file import LocalFileSource
from src.modules.knowledge.provider_policy import MINERU_POLICY

_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})
_HTML_MEDIA_TYPES = frozenset({"text/html", "application/xhtml+xml"})
_MEDIA_SUFFIXES = {
    "application/pdf": ".pdf",
    "application/msword": ".doc",
    "application/vnd.ms-excel": ".xls",
    "application/vnd.ms-powerpoint": ".ppt",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": ".pptx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "image/bmp": ".bmp",
    "image/gif": ".gif",
    "image/jp2": ".jp2",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


class UrlSourceError(RuntimeError):
    def __init__(self, category: KnowledgeErrorCategory) -> None:
        self.category = category
        super().__init__(category.value)


class ResolverPort(Protocol):
    async def resolve(self, host: str, port: int) -> tuple[str, ...]: ...


class SystemResolver:
    async def resolve(self, host: str, port: int) -> tuple[str, ...]:
        try:
            rows = await asyncio.get_running_loop().getaddrinfo(
                host,
                port,
                family=socket.AF_UNSPEC,
                type=socket.SOCK_STREAM,
            )
        except OSError:
            return ()
        return tuple(sorted({str(row[4][0]) for row in rows}))


@dataclass(frozen=True, slots=True)
class HttpHop:
    status: int
    headers: dict[str, str]


class HttpResponsePort(Protocol):
    hop: HttpHop

    def iter_bytes(self) -> AsyncIterator[bytes]: ...

    async def close(self) -> None: ...


class HttpTransportPort(Protocol):
    async def open(
        self, url: SecretStr, approved_addresses: tuple[str, ...]
    ) -> HttpResponsePort: ...


@dataclass(frozen=True, slots=True)
class DirectFileSource:
    staged: StagedSource
    canonical_url: SecretStr
    display_url: str
    identity_sha256: str


@dataclass(frozen=True, slots=True)
class PublicWebPageSource:
    canonical_url: SecretStr
    display_url: str
    identity_sha256: str


PreparedUrlSource = DirectFileSource | PublicWebPageSource


class _PinnedResolver(AbstractResolver):
    def __init__(self, addresses: tuple[str, ...]) -> None:
        self._addresses = addresses

    async def resolve(
        self,
        host: str,
        port: int = 0,
        family: socket.AddressFamily = socket.AF_INET,
    ) -> list[ResolveResult]:
        results: list[ResolveResult] = []
        for value in self._addresses:
            address = ip_address(value)
            resolved_family = socket.AF_INET6 if address.version == 6 else socket.AF_INET
            if family not in {socket.AF_UNSPEC, resolved_family}:
                continue
            results.append(
                ResolveResult(
                    hostname=host,
                    host=value,
                    port=port,
                    family=resolved_family,
                    proto=socket.IPPROTO_TCP,
                    flags=socket.AI_NUMERICHOST,
                )
            )
        return results

    async def close(self) -> None:
        return None


class _AioHttpResponse:
    def __init__(self, response: aiohttp.ClientResponse, session: aiohttp.ClientSession) -> None:
        self._response = response
        self._session = session
        self.hop = HttpHop(
            response.status, {key.lower(): value for key, value in response.headers.items()}
        )

    async def iter_bytes(self) -> AsyncIterator[bytes]:
        async for chunk in self._response.content.iter_chunked(1024 * 1024):
            yield chunk

    async def close(self) -> None:
        self._response.close()
        await self._session.close()


class AioHttpPinnedTransport:
    def __init__(self, *, total_timeout_seconds: float = 60.0) -> None:
        self.total_timeout_seconds = total_timeout_seconds

    async def open(self, url: SecretStr, approved_addresses: tuple[str, ...]) -> HttpResponsePort:
        connector = aiohttp.TCPConnector(
            resolver=_PinnedResolver(approved_addresses),
            use_dns_cache=False,
            force_close=True,
        )
        session = aiohttp.ClientSession(
            connector=connector,
            trust_env=False,
            auto_decompress=False,
            timeout=aiohttp.ClientTimeout(
                total=self.total_timeout_seconds,
                connect=15.0,
                sock_read=30.0,
            ),
        )
        try:
            response = await session.get(
                url.get_secret_value(),
                allow_redirects=False,
                headers={"Accept-Encoding": "identity"},
            )
        except Exception:
            await session.close()
            raise
        return _AioHttpResponse(response, session)


@dataclass(frozen=True, slots=True)
class PreflightUrl:
    canonical_url: SecretStr
    display_url: str
    identity_sha256: str
    approved_addresses: tuple[str, ...]
    host: str
    port: int


class UrlSourceRouter:
    def __init__(
        self,
        *,
        resolver: ResolverPort | None = None,
        transport: HttpTransportPort | None = None,
        store: ArtifactStore | None = None,
    ) -> None:
        self.resolver = resolver or SystemResolver()
        self.transport = transport or AioHttpPinnedTransport()
        self.store = store

    async def prepare(self, url: SecretStr, job_id: UUID) -> PreparedUrlSource:
        if self.store is None:
            raise RuntimeError("URL source store is not configured")
        current = await self.preflight(url)
        redirects = 0
        while True:
            try:
                response = await self.transport.open(
                    current.canonical_url,
                    current.approved_addresses,
                )
            except (TimeoutError, aiohttp.ClientError, OSError):
                raise UrlSourceError(KnowledgeErrorCategory.WEBPAGE_FETCH_FAILED) from None
            try:
                if response.hop.status in _REDIRECT_STATUSES:
                    if redirects >= 3:
                        raise UrlSourceError(KnowledgeErrorCategory.URL_REDIRECT_REJECTED)
                    location = response.hop.headers.get("location")
                    if not location:
                        raise UrlSourceError(KnowledgeErrorCategory.URL_REDIRECT_REJECTED)
                    redirect_url = urljoin(current.canonical_url.get_secret_value(), location)
                    current = await self.preflight(SecretStr(redirect_url))
                    redirects += 1
                    continue
                if response.hop.status != 200:
                    raise UrlSourceError(KnowledgeErrorCategory.WEBPAGE_FETCH_FAILED)

                media_type = self._media_type(response.hop.headers)
                if media_type in _HTML_MEDIA_TYPES:
                    return PublicWebPageSource(
                        current.canonical_url,
                        current.display_url,
                        current.identity_sha256,
                    )
                return await self._stage_direct_file(response, current, media_type, job_id)
            finally:
                await response.close()

    async def preflight(self, url: SecretStr) -> PreflightUrl:
        raw = url.get_secret_value()
        parsed = self._parse(raw)
        host = self._canonical_host(parsed.hostname)
        try:
            port = parsed.port or 443
        except ValueError:
            raise UrlSourceError(KnowledgeErrorCategory.URL_INVALID) from None
        if port != 443:
            raise UrlSourceError(KnowledgeErrorCategory.URL_INVALID)
        self._reject_ip_literal(host)
        path = parsed.path or "/"
        canonical = urlunsplit(("https", host, path, parsed.query, ""))
        display = urlunsplit(("https", host, path, "", ""))
        addresses = await self.resolver.resolve(host, port)
        if not addresses or any(not self._is_public_address(value) for value in addresses):
            raise UrlSourceError(KnowledgeErrorCategory.URL_NOT_PUBLIC)
        identity = hashlib.sha256(("url\0" + canonical).encode()).hexdigest()
        return PreflightUrl(
            SecretStr(canonical),
            display,
            identity,
            tuple(dict.fromkeys(addresses)),
            host,
            port,
        )

    async def _stage_direct_file(
        self,
        response: HttpResponsePort,
        source: PreflightUrl,
        media_type: str,
        job_id: UUID,
    ) -> DirectFileSource:
        assert self.store is not None
        suffix, display_name = self._file_metadata(source, response.hop.headers, media_type)
        content_length = self._content_length(response.hop.headers)
        if content_length is not None and content_length > self.store.max_source_bytes:
            raise UrlSourceError(KnowledgeErrorCategory.URL_DOWNLOAD_TOO_LARGE)

        try:
            staged = await self.store.stage_stream(job_id, response.iter_bytes(), suffix)
        except ArtifactStoreError as error:
            category = LocalFileSource.safe_error_category(error)
            if category is KnowledgeErrorCategory.SOURCE_EXCEEDS_LOCAL_LIMIT:
                category = KnowledgeErrorCategory.URL_DOWNLOAD_TOO_LARGE
            raise UrlSourceError(category) from None
        try:
            with staged.path.open("rb") as stream:
                prefix = stream.read(65_536)
            if not LocalFileSource.matches_signature(staged.path, suffix, prefix):
                raise UrlSourceError(KnowledgeErrorCategory.UNSUPPORTED_FILE_TYPE)
            staged = replace(
                staged,
                display_name=display_name,
                source_identity_sha256=source.identity_sha256,
                source_mime_type=media_type or staged.source_mime_type,
            )
            return DirectFileSource(
                staged,
                source.canonical_url,
                source.display_url,
                source.identity_sha256,
            )
        except UrlSourceError:
            self.store.discard_staged(staged)
            raise
        except OSError:
            self.store.discard_staged(staged)
            raise UrlSourceError(KnowledgeErrorCategory.FILE_UNREADABLE) from None

    @staticmethod
    def _media_type(headers: dict[str, str]) -> str:
        return headers.get("content-type", "").partition(";")[0].strip().lower()

    @staticmethod
    def _content_length(headers: dict[str, str]) -> int | None:
        try:
            value = int(headers.get("content-length", ""))
        except ValueError:
            return None
        return value if value >= 0 else None

    @classmethod
    def _file_metadata(
        cls,
        source: PreflightUrl,
        headers: dict[str, str],
        media_type: str,
    ) -> tuple[str, str]:
        filename = cls._content_disposition_filename(headers.get("content-disposition", ""))
        if not filename:
            filename = Path(unquote(urlsplit(source.display_url).path)).name
        suffix = Path(filename).suffix.lower() if filename else ""
        if suffix not in MINERU_POLICY.accepted_extensions:
            suffix = _MEDIA_SUFFIXES.get(media_type, "")
        if suffix not in MINERU_POLICY.accepted_extensions:
            raise UrlSourceError(KnowledgeErrorCategory.UNSUPPORTED_FILE_TYPE)
        safe_name = LocalFileSource.safe_display_name(filename or f"download{suffix}")
        if Path(safe_name).suffix.lower() != suffix:
            safe_name = f"download{suffix}"
        return suffix, safe_name

    @staticmethod
    def _content_disposition_filename(value: str) -> str:
        if not value:
            return ""
        message = Message()
        message["content-disposition"] = value
        filename = message.get_filename() or ""
        return Path(filename.replace("\\", "/")).name

    @staticmethod
    def _parse(raw: str) -> SplitResult:
        if (
            raw != raw.strip()
            or any(character.isspace() or ord(character) < 32 for character in raw)
            or "\\" in raw
        ):
            raise UrlSourceError(KnowledgeErrorCategory.URL_INVALID)
        try:
            parsed = urlsplit(raw)
        except ValueError:
            raise UrlSourceError(KnowledgeErrorCategory.URL_INVALID) from None
        if (
            parsed.scheme.lower() != "https"
            or not parsed.netloc
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            raise UrlSourceError(KnowledgeErrorCategory.URL_INVALID)
        return parsed

    @staticmethod
    def _canonical_host(value: str | None) -> str:
        if not value:
            raise UrlSourceError(KnowledgeErrorCategory.URL_INVALID)
        try:
            host = value.rstrip(".").encode("idna").decode("ascii").lower()
        except UnicodeError:
            raise UrlSourceError(KnowledgeErrorCategory.URL_INVALID) from None
        if not host or host == "localhost" or host.endswith(".localhost"):
            raise UrlSourceError(KnowledgeErrorCategory.URL_NOT_PUBLIC)
        return host

    @staticmethod
    def _reject_ip_literal(host: str) -> None:
        try:
            ip_address(host)
        except ValueError:
            return
        raise UrlSourceError(KnowledgeErrorCategory.URL_NOT_PUBLIC)

    @staticmethod
    def _is_public_address(value: str) -> bool:
        try:
            address = ip_address(value)
        except ValueError:
            return False
        return address.is_global and not any(
            (
                address.is_private,
                address.is_loopback,
                address.is_link_local,
                address.is_multicast,
                address.is_reserved,
                address.is_unspecified,
            )
        )
