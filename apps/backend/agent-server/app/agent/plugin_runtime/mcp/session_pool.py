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
    binding: ServerBinding
    task: asyncio.Task | None = None
    ready: asyncio.Event = field(default_factory=asyncio.Event)
    tools: dict | None = None
    error: str | None = None
    active: int = 0
    retired: bool = False
    attempts: int = 0
    retry_at: float = 0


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
        self.retiring: dict[asyncio.Task, ServerBinding] = {}
        self.inflight: set[asyncio.Task] = set()

    async def prepare(self, thread_id: str, servers: tuple[ServerBinding, ...]) -> None:
        thread = self.threads.setdefault(thread_id, _Thread())
        for binding in thread.sessions.keys() - set(servers):
            self._retire(thread.sessions.pop(binding))
        for binding in servers:
            existing = thread.sessions.get(binding)
            if (existing is not None and existing.error in {"mcpConnectionFailed", "mcpStartupTimeout"}
                    and existing.task is not None and existing.task.done() and self.clock() >= existing.retry_at):
                thread.sessions.pop(binding)
                session = _Session(binding, attempts=existing.attempts)
                thread.sessions[binding] = session
                session.task = asyncio.create_task(self._run(binding, session))
                continue
            if existing is None:
                session = _Session(binding)
                thread.sessions[binding] = session
                session.task = asyncio.create_task(self._run(binding, session))

    def invalidate(self, installation_id: str, server: str) -> None:
        for thread in self.threads.values():
            for binding in tuple(thread.sessions):
                if binding.installation_id == installation_id and binding.server == server:
                    self._retire(thread.sessions.pop(binding))

    async def _run(self, binding, session):
        try:
            # The transport owns its SDK contexts in this task, including shutdown.
            async with self.connect(binding) as tools:
                session.tools = tools
                session.ready.set()
                await asyncio.Future()
        except asyncio.CancelledError:
            raise
        except Exception as error:
            category = str(error)
            session.error = category if category in {
                "mcpAuthorizationRequired", "installationUnavailable", "mcpStartupTimeout",
            } else "mcpConnectionFailed"
            session.attempts += 1
            session.retry_at = self.clock() + min(60, 2 ** min(session.attempts, 6))
        finally:
            session.ready.set()

    def _retire(self, session, *, force=False):
        session.retired = True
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

    async def call(self, thread_id, binding, name, fingerprint, arguments):
        thread = self.threads.get(thread_id)
        session = thread.sessions.get(binding) if thread else None
        tool = session.tools.get(name) if session and session.tools is not None else None
        if tool is None or tool.fingerprint != fingerprint or session.error is not None:
            raise ValueError("toolBindingUnavailable")
        session.active += 1
        task = asyncio.current_task()
        if task is not None:
            self.inflight.add(task)
        try:
            return await tool.call(arguments)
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
        for task in tuple(self.inflight):
            task.cancel()
        await asyncio.gather(*self.inflight, return_exceptions=True)
        for thread in self.threads.values():
            for session in thread.sessions.values():
                self._retire(session, force=True)
        self.threads.clear()
        await asyncio.gather(*self.retired, return_exceptions=True)
