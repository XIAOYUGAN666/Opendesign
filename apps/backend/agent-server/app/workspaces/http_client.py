from __future__ import annotations

import asyncio
import logging
import sys
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from http.cookiejar import DefaultCookiePolicy
from time import perf_counter
from typing import Literal

import httpx
from langgraph_sdk.client import LangGraphClient

from app.workspace_runtime.environment import WorkspaceControlEnvironment


# The one Agent app lifespan owns this client. No request data or authority is
# stored here; callers still supply current complete URLs and bearer headers.
_active: tuple[asyncio.AbstractEventLoop, httpx.AsyncClient] | None = None


@dataclass(eq=False)
class _SdkSlot:
    identity: tuple[str, str] = field(repr=False)
    http: httpx.AsyncClient
    sdk: LangGraphClient
    borrowers: int = 0
    retired: bool = False


_sdk_current: _SdkSlot | None = None
_sdk_slots: set[_SdkSlot] = set()
_timing_logger = logging.getLogger("app.workspace_runtime.read_timing")


@contextmanager
def _read_timing(stage: Literal[
    "readiness", "binding", "thread-metadata", "recovery-lease-store",
    "sdk-slot-create", "thread-request", "api-request",
]) -> Iterator[None]:
    started = perf_counter()
    try:
        yield
    finally:
        elapsed_ms = (perf_counter() - started) * 1000
        _timing_logger.debug(
            "workspace read stage=%s elapsed_ms=%.3f", stage, elapsed_ms,
            extra={"stage": stage, "elapsed_ms": elapsed_ms},
        )


class _NoCookies(DefaultCookiePolicy):
    def set_ok(self, cookie, request):
        return False

    def return_ok(self, cookie, request):
        return False


def _reject_cookies(client: httpx.AsyncClient) -> httpx.AsyncClient:
    # These loopback protocols authorize only explicit bearer headers. Refuse
    # Set-Cookie at ingestion, avoiding cross-port state and concurrent clears.
    client.cookies.jar.set_policy(_NoCookies())
    return client


async def _new_sdk_slot(environment: WorkspaceControlEnvironment) -> _SdkSlot:
    identity = (
        environment.agent_server_url,
        environment.agent_server_runtime_token.get_secret_value(),
    )
    # Keep the SDK's explicit-network timeout/retry contract. The loopback
    # connection must never inherit proxy configuration or ambient API keys.
    client = _reject_cookies(httpx.AsyncClient(
        base_url=identity[0],
        headers={"authorization": "Bearer " + identity[1]},
        transport=httpx.AsyncHTTPTransport(retries=5, trust_env=False),
        trust_env=False,
        timeout=httpx.Timeout(connect=5, read=300, write=300, pool=5),
    ))
    try:
        return _SdkSlot(identity, client, LangGraphClient(client))
    except BaseException:
        await client.aclose()
        raise


@asynccontextmanager
async def workspace_http_client_lifespan() -> AsyncIterator[None]:
    global _active, _sdk_current
    if _active is not None:
        raise RuntimeError("Workspace HTTP client lifespan already active")
    client = _reject_cookies(httpx.AsyncClient(trust_env=False, timeout=5.0))
    _active = (asyncio.get_running_loop(), client)
    try:
        yield
    finally:
        body_error = sys.exception()
        _active = None
        _sdk_current = None
        slots = tuple(_sdk_slots)
        close_error = None
        try:
            for owned in (*(slot.http for slot in slots), client):
                try:
                    await owned.aclose()
                except BaseException as error:
                    if close_error is None:
                        close_error = error
        finally:
            _sdk_slots.clear()
        if body_error is None and close_error is not None:
            raise close_error


@asynccontextmanager
async def workspace_http_client() -> AsyncIterator[httpx.AsyncClient]:
    active = _active
    if active is not None and active[0] is asyncio.get_running_loop():
        yield active[1]
    else:
        # Standalone callers/tests own their short client, never a client tied
        # to another event loop or a previous application lifespan.
        async with _reject_cookies(httpx.AsyncClient(trust_env=False, timeout=5.0)) as client:
            yield client


@asynccontextmanager
async def workspace_runtime_http_client(
    *, transport: httpx.AsyncBaseTransport | None = None
) -> AsyncIterator[httpx.AsyncClient]:
    if transport is None:
        async with workspace_http_client() as client:
            yield client
    else:
        # A supplied transport belongs to this standalone request, never the
        # application pool (including tests that inject MockTransport).
        async with _reject_cookies(httpx.AsyncClient(
            transport=transport, trust_env=False, follow_redirects=False, timeout=5.0
        )) as client:
            yield client


@asynccontextmanager
async def workspace_runtime_sdk_client(
    environment: WorkspaceControlEnvironment,
) -> AsyncIterator[LangGraphClient]:
    global _sdk_current
    active = _active
    managed = active is not None and active[0] is asyncio.get_running_loop()
    identity = (
        environment.agent_server_url,
        environment.agent_server_runtime_token.get_secret_value(),
    )
    slot = _sdk_current if managed else None
    close_previous = None
    if slot is None or slot.identity != identity:
        with _read_timing("sdk-slot-create"):
            replacement = await _new_sdk_slot(environment)
        if managed:
            previous = _sdk_current
            _sdk_current = replacement
            _sdk_slots.add(replacement)
            if previous is not None:
                previous.retired = True
                if previous.borrowers == 0:
                    close_previous = previous
        slot = replacement
    slot.borrowers += 1
    try:
        if close_previous is not None:
            await close_previous.http.aclose()
            _sdk_slots.discard(close_previous)
        yield slot.sdk
    finally:
        slot.borrowers -= 1
        if not managed or (slot.retired and slot.borrowers == 0):
            await slot.http.aclose()
            _sdk_slots.discard(slot)
