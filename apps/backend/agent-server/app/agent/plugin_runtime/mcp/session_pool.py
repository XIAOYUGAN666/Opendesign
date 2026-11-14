"""Own each SDK connection in one task for its entire lifetime."""

import asyncio
from dataclasses import dataclass, field
from time import monotonic


@dataclass(frozen=True, slots=True)
class ServerBinding:
    installation_id: str
    version: str
    server: str
    authorization: str
    plugin_id: str = ""


@dataclass(slots=True)
class _Session:
    task: asyncio.Task | None = None
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    tools: dict | None = None
    error: str | None = None


@dataclass(slots=True)
class _Thread:
    sessions: dict[ServerBinding, _Session] = field(default_factory=dict)
    subscriptions: dict[str, float] = field(default_factory=dict)
    active: int = 0
    idle_since: float | None = None


class ThreadSessionPool:
    def __init__(self, connect, *, timeout=15, idle_seconds=60, clock=monotonic):
        self.connect = connect
        self.timeout = timeout
        self.idle_seconds = idle_seconds
        self.clock = clock
        self.threads: dict[str, _Thread] = {}
        self.retired: set[asyncio.Task] = set()

    async def prepare(self, thread_id: str, servers: tuple[ServerBinding, ...]) -> None:
        thread = self.threads.setdefault(thread_id, _Thread())
        for binding in thread.sessions.keys() - set(servers):
            self._retire(thread.sessions.pop(binding))
        for binding in servers:
            if binding not in thread.sessions:
                session = _Session()
                thread.sessions[binding] = session
                session.task = asyncio.create_task(self._run(binding, session))

    async def _run(self, binding, session):
        try:
            # The transport owns its SDK contexts in this task, including shutdown.
            async with self.connect(binding) as tools:
                session.tools = tools
                session.ready.set()
                await asyncio.Future()
        except asyncio.CancelledError:
            raise
        except Exception:
            session.error = "mcpConnectionFailed"
        finally:
            session.ready.set()

    def _retire(self, session):
        if session.task is not None:
            session.task.cancel()
            self.retired.add(session.task)
            session.task.add_done_callback(self.retired.discard)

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

    async def wait_for(self, thread_id: str, servers: set[ServerBinding]) -> dict:
        thread = self.threads.get(thread_id)
        if thread is None:
            return {}
        waits = [
            thread.sessions[binding].ready.wait()
            for binding in servers if binding in thread.sessions
        ]
        if waits:
            try:
                await asyncio.wait_for(asyncio.gather(*waits), timeout=self.timeout)
            except TimeoutError:
                pass
        return {binding: status for binding, status in self.read_thread_status(thread_id).items()
                if binding in servers}

    def read_thread_status(self, thread_id: str) -> dict:
        thread = self.threads.get(thread_id)
        if thread is None:
            return {}
        return {
            binding: {"tools": dict(session.tools or {}), "error": session.error,
                      "ready": session.tools is not None and session.error is None}
            for binding, session in thread.sessions.items()
        }

    async def close(self):
        for thread in self.threads.values():
            for session in thread.sessions.values():
                self._retire(session)
        self.threads.clear()
        await asyncio.gather(*self.retired, return_exceptions=True)
