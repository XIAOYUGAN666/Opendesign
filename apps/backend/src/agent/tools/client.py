"""One-dispatch DeepSeek Search/Fetch HTTP adapter."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from datetime import datetime, timezone
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

import httpx

from src.agent.tools.errors import safe_tool_error_text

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
    def __init__(
        self, category: WebErrorCategory, outcome: WebDispatchOutcome, details: tuple[str, ...] = ()
    ) -> None:
        self.category = category
        self.outcome = outcome
        self.details = details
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


class DeepSeekWebClient:
    """Borrow an app-owned AsyncClient configured with TLS, no proxy or retries.

    The lifespan owner must create it with trust_env=False and default verified TLS.
    Requests deliberately do not inherit client query, auth, headers or cookies.
    """

    def __init__(self, http: httpx.AsyncClient, environment: ToolEnvironment) -> None:
        self._http = http
        self._environment = environment

    async def search(self, request: WebSearchInput) -> WebSearchResult:
        payload = await self._request("search", {**request.model_dump(exclude_none=True), "need_content": False})
        try:
            rows = payload["results"]
            if not isinstance(rows, list):
                raise ValueError
            results = []
            for row in rows:
                if not isinstance(row, dict):
                    raise ValueError
                url = row["url"]
                date = row.get("date")
                if date is not None and not isinstance(date, str):
                    raise ValueError
                published_at = datetime.fromisoformat(date.replace("Z", "+00:00")) if date is not None else None
                if published_at is not None and published_at.tzinfo is None:
                    raise ValueError
                try:
                    validate_public_web_url(url)
                except ValueError:
                    continue
                site_icon = row.get("site_icon")
                if isinstance(site_icon, str):
                    try:
                        validate_public_web_url(site_icon)
                    except ValueError:
                        site_icon = None
                results.append(WebSearchResultItem(
                    title=row["title"], url=url, snippet=row["snippet"],
                    summary=row["summary"], content=row["content"],
                    rerank_score=row["rerank_score"], authority=row["authority"],
                    date=published_at, site_name=row.get("site_name"), site_icon=site_icon,
                ))
            return WebSearchResult(query=request.query, results=results, fetched_at=datetime.now(timezone.utc))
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
        # DeepSeek can prepend a Mintlify deployment envelope to the Markdown.
        # Strip it before calculating the public offsets and content digest.
        if not httpx.URL(request.url).path.lower().endswith(".json"):
            content = _without_mintlify_envelope(content)
        if not content.strip():
            raise WebToolError("extraction_failed", "known")
        encoded = content.encode("utf-8")
        total = len(content)
        return WebFetchResult(
            url=request.url, title=title, content=content, fetched_at=datetime.now(timezone.utc),
            content_sha256=hashlib.sha256(encoded).hexdigest(), total_chars=total,
            start_char=0, end_char=total, next_start_char=None,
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
        rejected: WebToolError | None = None
        try:
            async with asyncio.timeout(self._environment.web_timeout_seconds):
                response = await self._http.send(request, stream=True, auth=None, follow_redirects=False)
                try:
                    if response.status_code != 200:
                        category = self._status_category(response.status_code, operation)
                        status = str(response.status_code)
                        rejected = WebToolError(category, "known", (status,))
                        try:
                            detail = await self._error_detail(response, key.get_secret_value())
                        except httpx.HTTPError:
                            raise rejected from None
                        raise WebToolError(category, "known", (status, detail) if detail else (status,))
                    body = bytearray()
                    async for chunk in response.aiter_bytes():
                        body.extend(chunk)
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
            if rejected is not None:
                raise rejected from None
            raise WebToolError("timeout", "unknown") from None
        except httpx.ConnectError:
            raise WebToolError("upstream_unavailable", "not_dispatched") from None
        except httpx.DecodingError:
            raise WebToolError("invalid_response", "known") from None
        except httpx.HTTPError:
            if rejected is not None:
                raise rejected from None
            raise WebToolError("upstream_unavailable", "unknown") from None

    @staticmethod
    async def _error_detail(response: httpx.Response, secret: str) -> str | None:
        media_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
        if media_type != "text/plain" and media_type != "application/json" and not media_type.endswith("+json"):
            return None
        body = bytearray()
        async for chunk in response.aiter_bytes():
            if len(body) + len(chunk) > 16384:
                return None
            body.extend(chunk)
        try:
            if media_type == "text/plain":
                message = body.decode("utf-8")
            else:
                value = json.loads(body)
                error = value.get("error") if isinstance(value, dict) else None
                message = error.get("message") if isinstance(error, dict) else None
        except (ValueError, RecursionError):
            return None
        return safe_tool_error_text(message, secrets=(secret,)) if isinstance(message, str) else None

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
