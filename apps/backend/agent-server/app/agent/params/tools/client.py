"""One-dispatch, bounded DeepSeek Search/Fetch HTTP adapter."""

from __future__ import annotations

import asyncio
import codecs
import hashlib
import json
import re
from datetime import datetime, timezone
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

import httpx

from .environment import ToolEnvironment, load_tool_environment
from .schemas import (
    WebFetchInput,
    WebFetchResult,
    WebSearchInput,
    WebSearchResult,
    WebSearchResultItem,
    validate_public_web_url,
)


WebErrorCategory = Literal[
    "not_configured", "invalid_parameters", "url_not_allowed", "authentication_failed",
    "insufficient_balance", "rate_limited", "timeout", "extraction_failed",
    "upstream_unavailable", "invalid_response", "response_too_large",
]
WebDispatchOutcome = Literal["not_dispatched", "known", "unknown"]


class WebToolError(RuntimeError):
    def __init__(self, category: WebErrorCategory, outcome: WebDispatchOutcome) -> None:
        self.category = category
        self.outcome = outcome
        super().__init__(category)


def _without_mintlify_envelope(content: str) -> str:
    if not re.match(r'^\s*\{\s*"docsConfig"\s*:', content):
        return content
    candidate = content.lstrip()
    try:
        envelope, end = json.JSONDecoder().raw_decode(candidate)
    except (ValueError, RecursionError):
        return content
    if not {"docsConfig", "deployment", "page", "chunks"}.issubset(envelope):
        return content
    return candidate[end:].lstrip("\r\n")


class _FetchContentBudget:
    """Count the root content string while streaming; json.loads validates the document.

    Other values use the standard JSON decoder. Only an unfinished content string
    needs scanning, so this does not maintain another provider response schema.
    """

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._utf8 = codecs.getincrementaldecoder("utf-8")()
        self._json = json.JSONDecoder()
        self._buffer = ""
        self._state = "root"
        self._key = ""
        self._size = 0
        self._surrogate: int | None = None

    def feed(self, chunk: bytes, *, final: bool = False) -> None:
        try:
            self._buffer += self._utf8.decode(chunk, final=final)
            self._scan()
        except (UnicodeError, ValueError, RecursionError):
            raise WebToolError("invalid_response", "known") from None

    def _count(self, text: str) -> None:
        if len(text) == 1 and 0xD800 <= ord(text) <= 0xDFFF:
            code = ord(text)
            if 0xD800 <= code <= 0xDBFF and self._surrogate is None:
                self._surrogate = code
                return
            if 0xDC00 <= code <= 0xDFFF and self._surrogate is not None:
                self._surrogate = None
                self._size += 4
            else:
                raise ValueError
        else:
            if self._surrogate is not None:
                raise ValueError
            self._size += len(text.encode("utf-8"))
        if self._size > self._limit:
            raise WebToolError("response_too_large", "known")

    def _scan(self) -> None:
        while self._buffer:
            if self._state == "content":
                match = re.match(r'[^"\\\x00-\x1f]+', self._buffer)
                if match:
                    self._count(match[0])
                    self._buffer = self._buffer[match.end():]
                    continue
                if self._buffer[0] == '"':
                    if self._surrogate is not None:
                        raise ValueError
                    self._buffer = self._buffer[1:]
                    self._state = "after"
                    continue
                if self._buffer[0] != "\\":
                    raise ValueError
                if len(self._buffer) < 2:
                    return
                escape_length = 6 if self._buffer[1] == "u" else 2
                if len(self._buffer) < escape_length:
                    return
                escaped = self._json.decode('"' + self._buffer[:escape_length] + '"')
                self._count(escaped)
                self._buffer = self._buffer[escape_length:]
                continue

            self._buffer = self._buffer.lstrip(" \t\r\n")
            if not self._buffer:
                return
            if self._state in {"root", "colon", "after"}:
                character = self._buffer[0]
                expected = {"root": "{", "colon": ":", "after": ",}"}[self._state]
                if character not in expected:
                    raise ValueError
                self._buffer = self._buffer[1:]
                if character == "}":
                    self._state = "done"
                else:
                    self._state = "value" if character == ":" else "key"
            elif self._state == "done":
                return  # Complete document validation belongs to json.loads.
            elif self._state == "value" and self._key == "content" and self._buffer[0] == '"':
                self._buffer = self._buffer[1:]
                self._size = 0
                self._state = "content"
            else:
                if self._state == "key" and self._buffer[0] == "}":
                    self._state = "done"
                    return
                try:
                    value, end = self._json.raw_decode(self._buffer)
                except ValueError:
                    return  # Incomplete values are bounded by the transport budget.
                if self._state == "key":
                    if not isinstance(value, str):
                        raise ValueError
                    self._key = value
                    self._state = "colon"
                else:
                    # A numeric token may still be arriving in the next chunk.
                    if end == len(self._buffer):
                        return
                    self._state = "after"
                self._buffer = self._buffer[end:]


class DeepSeekWebClient:
    """Borrow an app-owned AsyncClient configured with TLS, no proxy or retries.

    The lifespan owner must create it with trust_env=False and default verified TLS.
    Requests deliberately do not inherit client query, auth, headers or cookies.
    """

    def __init__(self, http: httpx.AsyncClient, environment: ToolEnvironment) -> None:
        self._http = http
        self._environment = environment

    async def search(self, request: WebSearchInput) -> WebSearchResult:
        payload = await self._request("search", {"query": request.query, "count": request.count, "need_content": False})
        try:
            rows = payload["results"]
            if not isinstance(rows, list):
                raise ValueError
            results = []
            for row in rows:
                if not isinstance(row, dict):
                    raise ValueError
                title, url = row["title"], row["url"]
                summary = row.get("summary", row.get("snippet"))
                date = row.get("date")
                if not all(isinstance(value, str) for value in (title, url, summary)):
                    raise ValueError
                if date is not None and not isinstance(date, str):
                    raise ValueError
                published_at = datetime.fromisoformat(date.replace("Z", "+00:00")) if date is not None else None
                if published_at is not None and published_at.tzinfo is None:
                    raise ValueError
                try:
                    validate_public_web_url(url)
                except ValueError:
                    continue
                site_name = row.get("site_name")
                site_icon = row.get("site_icon")
                short_snippet = row.get("snippet")
                if isinstance(site_icon, str):
                    try:
                        validate_public_web_url(site_icon)
                    except ValueError:
                        site_icon = None
                results.append(WebSearchResultItem(
                    title=title,
                    url=url,
                    snippet=summary[:1500],
                    published_at=published_at,
                    site_name=site_name.strip()[:200] or None if isinstance(site_name, str) else None,
                    site_icon=site_icon if isinstance(site_icon, str) else None,
                    short_snippet=short_snippet.strip()[:1500] or None if isinstance(short_snippet, str) else None,
                ))
            return WebSearchResult(query=request.query, results=results[:request.count], fetched_at=datetime.now(timezone.utc))
        except (KeyError, ValueError, TypeError, OverflowError):
            raise WebToolError("invalid_response", "known") from None

    async def fetch(self, request: WebFetchInput) -> WebFetchResult:
        payload = await self._request("fetch", {"url": request.url})
        title, content = payload.get("title"), payload.get("content")
        if not isinstance(title, str) or not isinstance(content, str):
            raise WebToolError("invalid_response", "known")
        try:
            encoded = content.encode("utf-8")
        except UnicodeError:
            raise WebToolError("invalid_response", "known") from None
        if len(encoded) > self._environment.web_content_max_bytes:
            raise WebToolError("response_too_large", "known")
        # DeepSeek can prepend a Mintlify deployment envelope to the Markdown.
        # Strip it before calculating the public offsets and content digest.
        if not httpx.URL(request.url).path.lower().endswith(".json"):
            content = _without_mintlify_envelope(content)
        if not content.strip():
            raise WebToolError("extraction_failed", "known")
        encoded = content.encode("utf-8")
        total = len(content)
        start = min(request.start_char, total)
        end = min(start + request.max_chars, total)
        return WebFetchResult(
            url=request.url, title=title, content=content[start:end], fetched_at=datetime.now(timezone.utc),
            content_sha256=hashlib.sha256(encoded).hexdigest(), total_chars=total,
            start_char=start, end_char=end, next_start_char=end if end < total else None,
        )

    async def _request(self, operation: Literal["search", "fetch"], payload: dict[str, object]) -> dict:
        key = self._environment.deepseek_search_api_key
        if key is None:
            raise WebToolError("not_configured", "not_dispatched")
        timeout = httpx.Timeout(self._environment.web_timeout_seconds, connect=self._environment.web_connect_timeout_seconds)
        request = httpx.Request(
            "POST", f"https://api.deepseek.com/v1/tools/{operation}", json=payload,
            headers={"Authorization": "Bearer " + key.get_secret_value(), "Accept": "application/json"},
            extensions={"timeout": timeout.as_dict()},
        )
        try:
            async with asyncio.timeout(self._environment.web_timeout_seconds):
                response = await self._http.send(request, stream=True, auth=None, follow_redirects=False)
                try:
                    if response.status_code != 200:
                        raise WebToolError(self._status_category(response.status_code, operation), "known")
                    body = bytearray()
                    content_budget = _FetchContentBudget(self._environment.web_content_max_bytes) if operation == "fetch" else None
                    async for chunk in response.aiter_bytes():
                        if len(body) + len(chunk) > self._environment.web_response_max_bytes:
                            raise WebToolError("response_too_large", "known")
                        body.extend(chunk)
                        if content_budget is not None:
                            content_budget.feed(chunk)
                    if content_budget is not None:
                        content_budget.feed(b"", final=True)
                    try:
                        result = json.loads(body)
                    except (ValueError, UnicodeError, RecursionError):
                        raise WebToolError("invalid_response", "known") from None
                    if not isinstance(result, dict):
                        raise WebToolError("invalid_response", "known")
                    return result
                finally:
                    await response.aclose()
        except (httpx.ConnectTimeout, httpx.PoolTimeout):
            raise WebToolError("timeout", "not_dispatched") from None
        except (TimeoutError, httpx.TimeoutException):
            raise WebToolError("timeout", "unknown") from None
        except httpx.ConnectError:
            raise WebToolError("upstream_unavailable", "not_dispatched") from None
        except httpx.DecodingError:
            raise WebToolError("invalid_response", "known") from None
        except httpx.HTTPError:
            raise WebToolError("upstream_unavailable", "unknown") from None

    @staticmethod
    def _status_category(status: int, operation: str) -> WebErrorCategory:
        return {
            400: "invalid_parameters", 401: "authentication_failed", 402: "insufficient_balance",
            403: "authentication_failed", 404: "extraction_failed" if operation == "fetch" else "upstream_unavailable",
            408: "timeout", 413: "response_too_large", 429: "rate_limited",
        }.get(status, "upstream_unavailable")

# The application lifespan owns the pool; request/graph tasks on the same loop
# borrow it even when ASGI does not propagate the lifespan task context.
_active_web_client: tuple[asyncio.AbstractEventLoop, httpx.AsyncClient] | None = None


def _new_web_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.AsyncHTTPTransport(retries=0, trust_env=False, verify=True),
        trust_env=False, follow_redirects=False, verify=True,
    )


@asynccontextmanager
async def web_tool_client_lifespan() -> AsyncIterator[None]:
    global _active_web_client
    if _active_web_client is not None:
        raise RuntimeError("web client lifespan already active")
    client = _new_web_http_client()
    _active_web_client = (asyncio.get_running_loop(), client)
    try:
        yield
    finally:
        _active_web_client = None
        await client.aclose()


@asynccontextmanager
async def borrow_web_client() -> AsyncIterator[DeepSeekWebClient]:
    active = _active_web_client
    if active is not None and active[0] is asyncio.get_running_loop():
        yield DeepSeekWebClient(active[1], load_tool_environment())
    else:
        async with _new_web_http_client() as client:
            yield DeepSeekWebClient(client, load_tool_environment())
