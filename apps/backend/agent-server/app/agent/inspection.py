from __future__ import annotations

import asyncio
from collections.abc import Callable
from concurrent.futures import Future
from threading import Lock
from typing import Any

from app.agent.composition import build_agent_graph
from app.agent.params.backend.attachments import AttachmentBackend
from app.agent.params.middleware.attachments import AttachmentMiddleware
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.skills.paths import managed_empty_skills_dir


class InspectionGraphCache:
    """Process-local inert topology, never a Thread or execution resource cache.

    A concurrent Future also permits independent event loops to await the same
    build. Cancelling one reader cannot cancel compilation or other readers.
    Failed builds are shared with current waiters but never cached for retry.
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self._graph: Any = None
        self._pending: Future[Any] | None = None

    async def get(self, build: Callable[..., Any]) -> Any:
        with self._lock:
            if self._graph is not None:
                return self._graph
            pending = self._pending
            if pending is None:
                pending = self._pending = Future()
                # Submit while holding the lock so every waiter observes the
                # same build, including callers on other event loops.
                try:
                    asyncio.get_running_loop().run_in_executor(
                        None, self._build, build, pending
                    )
                except BaseException:
                    self._pending = None
                    raise
        return await asyncio.shield(asyncio.wrap_future(pending))

    def _build(self, build: Callable[..., Any], pending: Future[Any]) -> None:
        try:
            graph = build(
                model_environment=ModelEnvironment("inspection-only", "inspection-only"),
                skills_root=managed_empty_skills_dir(),
                workspace_session=object(),
                attachment_backend=AttachmentBackend(None, None),
                attachment_middleware=AttachmentMiddleware(None, None),
            )
        except BaseException as error:
            with self._lock:
                self._pending = None
                pending.set_exception(error)
        else:
            with self._lock:
                self._graph = graph
                self._pending = None
                pending.set_result(graph)


# Replace this private instance in isolated tests; production lifetime follows
# the process/code reload. No runtime reset endpoint or persistent cache exists.
_cache = InspectionGraphCache()


async def get_inspection_graph(build: Callable[..., Any] | None = None) -> Any:
    return await _cache.get(build or build_agent_graph)
