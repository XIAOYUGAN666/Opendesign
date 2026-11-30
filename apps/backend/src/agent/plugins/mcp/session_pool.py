"""Own each SDK connection in one task for its entire lifetime."""

import asyncio
from collections import OrderedDict
from dataclasses import dataclass, field
from itertools import count
from time import monotonic

from mcp.shared.exceptions import MCPError
from mcp.types import CONNECTION_CLOSED

from .discovery import CatalogTool, DiscoveredTool
from .transport import SessionTools

_CATALOG_CACHE_SIZE = 32
_CATALOG_CACHE_TTL = 30 * 60


@dataclass(frozen=True, slots=True)
class ServerBinding:
    installation_id: str
    version: str
    server: str
    authorization: str
    plugin_id: str = ""
    catalog_cacheable: bool = False

    @property
    def connector_instance_id(self) -> str:
        return f"{self.installation_id}.{self.server}"


@dataclass(slots=True)
class _CachedCatalog:
    expires_at: float
    tools: dict[str, CatalogTool]


@dataclass(slots=True)
class _Session:
    binding: ServerBinding
    generation: int
    task: asyncio.Task | None = None
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    tools: dict | None = None
    error: str | None = None
    active: int = 0
    retired: bool = False
    attempts: int = 0
    retry_at: float = 0
    cache_publishable: bool = True
    configuration_changed: bool = False

    @property
    def disconnected(self) -> bool:
        return isinstance(self.tools, SessionTools) and self.tools.disconnected.is_set()

    @property
    def catalog_ready(self) -> bool:
        return (self.tools is not None and self.error is None and not self.disconnected
                and not self.retired
                and (not isinstance(self.tools, SessionTools) or self.tools.catalog_ready.is_set()))

    async def wait_until_settled(self) -> None:
        await self.ready.wait()
        if (isinstance(self.tools, SessionTools) and not self.retired
                and not self.disconnected and self.error is None):
            await self.tools.catalog_ready.wait()


@dataclass(slots=True)
class _Thread:
    sessions: dict[ServerBinding, _Session] = field(default_factory=dict)
    subscriptions: dict[str, float] = field(default_factory=dict)
    active: int = 0
    idle_since: float | None = None
    connector_limit: frozenset[str] | None = None


class ThreadSessionPool:
    def __init__(self, connect, *, timeout=15, idle_seconds=60, clock=monotonic):
        self.connect = connect
        self.timeout = timeout
        self.idle_seconds = idle_seconds
        self.clock = clock
        self.threads: dict[str, _Thread] = {}
        self.retired: set[asyncio.Task] = set()
        self.retiring: dict[asyncio.Task, ServerBinding] = {}
        self.inflight: set[asyncio.Task] = set()
        self._generations = count(1)
        self._catalogs: OrderedDict[ServerBinding, _CachedCatalog] = OrderedDict()

    async def prepare(
        self, thread_id: str, servers: tuple[ServerBinding, ...], *,
        connector_limit: frozenset[str] | None = None,
    ) -> tuple[ServerBinding, ...]:
        thread = self.threads.setdefault(thread_id, _Thread())
        if connector_limit is not None:
            previous = thread.connector_limit
            thread.connector_limit = connector_limit if previous is None else previous & connector_limit
        if thread.connector_limit is not None:
            servers = tuple(binding for binding in servers if binding.connector_instance_id in thread.connector_limit)
        for binding in thread.sessions.keys() - set(servers):
            self._retire(thread.sessions.pop(binding))
        for binding in servers:
            existing = thread.sessions.get(binding)
            if (existing is not None and not existing.configuration_changed
                    and existing.error in {"mcpConnectionFailed", "mcpStartupTimeout"}
                    and existing.task is not None and existing.task.done() and self.clock() >= existing.retry_at):
                thread.sessions.pop(binding)
                session = _Session(binding, next(self._generations), attempts=existing.attempts)
                thread.sessions[binding] = session
                session.task = asyncio.create_task(self._run(binding, session))
                continue
            if existing is None:
                session = _Session(binding, next(self._generations))
                thread.sessions[binding] = session
                session.task = asyncio.create_task(self._run(binding, session))
        return servers

    def invalidate(self, installation_id: str, server: str) -> None:
        self._invalidate(installation_id, server, preserve_retained=False)

    def configuration_changed(self, installation_id: str, server: str) -> None:
        self._invalidate(installation_id, server, preserve_retained=True)

    def _invalidate(self, installation_id: str, server: str, *, preserve_retained: bool) -> None:
        for binding in tuple(self._catalogs):
            if binding.installation_id == installation_id and binding.server == server:
                del self._catalogs[binding]
        for thread in self.threads.values():
            for binding, session in tuple(thread.sessions.items()):
                if binding.installation_id == installation_id and binding.server == server:
                    if preserve_retained and thread.active and session.tools is not None:
                        session.configuration_changed = True
                        session.cache_publishable = False
                    else:
                        self._retire(thread.sessions.pop(binding))

    def cached_tools(self, binding: ServerBinding) -> dict[str, CatalogTool]:
        catalog = self._catalogs.get(binding)
        if catalog is None:
            return {}
        if catalog.expires_at <= self.clock():
            del self._catalogs[binding]
            return {}
        self._catalogs.move_to_end(binding)
        return {
            name: CatalogTool(tool.descriptor.model_copy(deep=True), tool.fingerprint)
            for name, tool in catalog.tools.items()
        }

    def _invalidate_catalog(self, session: _Session) -> None:
        if session.retired or session.configuration_changed or not session.binding.catalog_cacheable:
            return
        self._catalogs.pop(session.binding, None)
        # A session-specific relist can't establish a reusable startup catalog.
        # Connections still starting at this point may publish stale definitions.
        for thread in self.threads.values():
            if current := thread.sessions.get(session.binding):
                current.cache_publishable = False

    def _publish_startup_catalog(self, session: _Session) -> None:
        binding = session.binding
        if not binding.catalog_cacheable or not session.cache_publishable or session.retired:
            return
        definitions = {
            name: tool.catalog_definition() for name, tool in (session.tools or {}).items()
            if isinstance(tool, DiscoveredTool)
        }
        for thread in self.threads.values():
            current = thread.sessions.get(binding)
            if current is not None and current.generation < session.generation:
                current.cache_publishable = False
        if not definitions:
            self._catalogs.pop(binding, None)
            return
        self._catalogs[binding] = _CachedCatalog(self.clock() + _CATALOG_CACHE_TTL, definitions)
        self._catalogs.move_to_end(binding)
        if len(self._catalogs) > _CATALOG_CACHE_SIZE:
            self._catalogs.popitem(last=False)

    async def _run(self, binding, session):
        try:
            # The transport owns its SDK contexts in this task, including shutdown.
            async with self.connect(binding) as tools:
                session.tools = tools
                if isinstance(tools, SessionTools):
                    tools.on_invalidate = lambda: self._invalidate_catalog(session)
                    if tools.catalog_revision:
                        self._invalidate_catalog(session)
                if not session.disconnected:
                    self._publish_startup_catalog(session)
                session.ready.set()
                if not isinstance(tools, SessionTools):
                    await asyncio.Future()
                else:
                    await tools.disconnected.wait()
                    self._record_failure(session, "mcpConnectionFailed")
                    # Let outstanding calls read the SDK's disconnect result before closing.
                    if session.active:
                        self._retire(session)
                        await asyncio.Future()
        except asyncio.CancelledError:
            raise
        except Exception as error:
            category = str(error)
            self._record_failure(session, category if category in {
                "mcpAuthorizationRequired", "installationUnavailable", "mcpStartupTimeout",
            } else "mcpConnectionFailed")
        finally:
            if isinstance(session.tools, SessionTools):
                session.tools.on_invalidate = None
                session.tools.catalog_ready.set()
            session.ready.set()

    def _record_failure(self, session: _Session, category: str) -> None:
        if session.error is not None:
            return
        session.error = category
        session.attempts += 1
        session.retry_at = self.clock() + min(60, 2 ** min(session.attempts, 6))
        if category in {"mcpAuthorizationRequired", "installationUnavailable"}:
            self._invalidate_catalog(session)

    def _retire(self, session, *, force=False):
        session.retired = True
        session.ready.set()
        if isinstance(session.tools, SessionTools):
            session.tools.catalog_ready.set()
        task = session.task
        if task is None or task.done():
            return
        if task not in self.retiring:
            self.retiring[task] = session.binding
            task.add_done_callback(self.retiring.pop)
        if force or not session.active:
            task.cancel()
            self.retired.add(task)
            task.add_done_callback(self.retired.discard)

    async def call(self, thread_id, binding, name, fingerprint, arguments, *, generation=None, catalog_revision=None):
        thread = self.threads.get(thread_id)
        session = thread.sessions.get(binding) if thread else None
        tool = session.tools.get(name) if session and session.tools is not None else None
        if (tool is None or tool.fingerprint != fingerprint or not session.catalog_ready
                or (generation is not None and generation != session.generation)
                or (catalog_revision is not None and catalog_revision != getattr(session.tools, "catalog_revision", 0))):
            raise ValueError("toolBindingUnavailable")
        session.active += 1
        task = asyncio.current_task()
        if task is not None:
            self.inflight.add(task)
        try:
            return await tool.call(arguments)
        except MCPError as error:
            if error.code == CONNECTION_CLOSED:
                self._record_failure(session, "mcpConnectionFailed")
                self._retire(session)
            raise
        finally:
            session.active -= 1
            if task is not None:
                self.inflight.discard(task)
            if session.retired and not session.active:
                self._retire(session)

    def subscribe_thread(self, thread_id: str, subscription_id: str, ttl: float = 30) -> None:
        thread = self.threads.setdefault(thread_id, _Thread())
        thread.subscriptions[subscription_id] = self.clock() + ttl
        thread.idle_since = None

    def unsubscribe_thread(self, thread_id: str, subscription_id: str) -> None:
        thread = self.threads.get(thread_id)
        if thread is not None:
            thread.subscriptions.pop(subscription_id, None)
            self._mark_idle(thread, self.clock())

    def retain(self, thread_id: str) -> None:
        thread = self.threads.setdefault(thread_id, _Thread())
        thread.active += 1
        thread.idle_since = None

    def release(self, thread_id: str) -> None:
        thread = self.threads[thread_id]
        if thread.active == 0:
            raise ValueError("threadNotRetained")
        thread.active -= 1
        if not thread.active:
            for binding, session in tuple(thread.sessions.items()):
                if session.configuration_changed:
                    self._retire(thread.sessions.pop(binding))
        self._mark_idle(thread, self.clock())

    def _mark_idle(self, thread, now):
        if not thread.subscriptions and not thread.active and thread.idle_since is None:
            thread.idle_since = now

    def reap(self) -> None:
        now = self.clock()
        for thread_id, thread in tuple(self.threads.items()):
            thread.subscriptions = {
                key: expiry for key, expiry in thread.subscriptions.items() if expiry > now
            }
            self._mark_idle(thread, now)
            if thread.idle_since is not None and now - thread.idle_since >= self.idle_seconds:
                for session in thread.sessions.values():
                    self._retire(session)
                del self.threads[thread_id]

    async def wait_for(self, thread_id: str, servers: set[ServerBinding], *, timeout: float | None = None) -> dict:
        thread = self.threads.get(thread_id)
        if thread is None:
            return {}
        budget = self.timeout if timeout is None else timeout
        if budget > 0:
            waits = [thread.sessions[binding].wait_until_settled()
                     for binding in servers if binding in thread.sessions]
            try:
                await asyncio.wait_for(asyncio.gather(*waits), timeout=budget)
            except TimeoutError:
                pass
        return {binding: status for binding, status in self.read_thread_status(thread_id).items()
                if binding in servers}

    def read_thread_status(self, thread_id: str) -> dict:
        thread = self.threads.get(thread_id)
        if thread is None:
            return {}
        return {
            binding: {"tools": dict(session.tools or {}) if session.catalog_ready else {},
                      "error": session.error or ("mcpConnectionFailed" if session.disconnected else None),
                      "serverName": getattr(session.tools, "server_name", None),
                      "generation": session.generation,
                      "catalogRevision": getattr(session.tools, "catalog_revision", 0),
                      "ready": session.catalog_ready}
            for binding, session in thread.sessions.items()
        }

    async def close(self):
        for task in tuple(self.inflight):
            task.cancel()
        await asyncio.gather(*self.inflight, return_exceptions=True)
        for thread in self.threads.values():
            for session in thread.sessions.values():
                self._retire(session, force=True)
        self.threads.clear()
        self._catalogs.clear()
        await asyncio.gather(*self.retired, return_exceptions=True)
