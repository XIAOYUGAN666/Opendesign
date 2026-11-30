from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import threading
from contextvars import ContextVar
from pathlib import Path

import pytest

from src.agent.runtime.inspection import InspectionGraphCache


@pytest.mark.asyncio
async def test_cold_compilation_does_not_capture_first_readers_request_context():
    request_identity = ContextVar("inspection_request_fixture", default=None)
    token = request_identity.set("first-reader")
    try:
        assert await InspectionGraphCache().get(lambda **_: request_identity.get()) is None
    finally:
        request_identity.reset(token)


@pytest.mark.asyncio
async def test_concurrent_inspection_compiles_once_and_keeps_only_inert_ports():
    cache = InspectionGraphCache()
    entered = threading.Event()
    release = threading.Event()
    calls = []
    graph = object()

    def build(**kwargs):
        calls.append(kwargs)
        entered.set()
        assert release.wait(5)
        return graph

    first = asyncio.create_task(cache.get(build))
    assert await asyncio.to_thread(entered.wait, 5)
    others = [asyncio.create_task(cache.get(build)) for _ in range(8)]
    await asyncio.sleep(0)
    release.set()
    assert await asyncio.gather(first, *others) == [graph] * 9
    assert await cache.get(build) is graph
    assert len(calls) == 1
    assert calls[0]["skills_root"].name == "empty"
    assert calls[0]["attachment_backend"].client is None
    assert calls[0]["attachment_middleware"].client is None
    assert calls[0]["model_environment"].openai_api_key == "inspection-only"
    assert "backend" not in calls[0]
    assert "plugin_catalog" not in calls[0]
    assert "effective_run_context" not in calls[0]


@pytest.mark.asyncio
async def test_failed_build_is_shared_by_waiters_and_next_call_retries():
    cache = InspectionGraphCache()
    entered = threading.Event()
    release = threading.Event()
    failure = RuntimeError("fixture compile failure")
    calls = 0

    def build(**_):
        nonlocal calls
        calls += 1
        if calls == 1:
            entered.set()
            assert release.wait(5)
            raise failure
        return "retried"

    first = asyncio.create_task(cache.get(build))
    assert await asyncio.to_thread(entered.wait, 5)
    second = asyncio.create_task(cache.get(build))
    await asyncio.sleep(0)
    release.set()
    assert await asyncio.gather(first, second, return_exceptions=True) == [failure, failure]
    assert await cache.get(build) == "retried"
    assert calls == 2


@pytest.mark.asyncio
async def test_cancelled_reader_does_not_cancel_shared_compilation():
    cache = InspectionGraphCache()
    entered = threading.Event()
    release = threading.Event()
    calls = 0

    def build(**_):
        nonlocal calls
        calls += 1
        entered.set()
        assert release.wait(5)
        return "compiled"

    first = asyncio.create_task(cache.get(build))
    assert await asyncio.to_thread(entered.wait, 5)
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    second = asyncio.create_task(cache.get(build))
    release.set()
    assert await second == "compiled"
    assert calls == 1


def test_official_graph_reader_copies_request_resources_and_isolates_checkpoint_state(tmp_path):
    # The official API reads deployment settings at import. Keep that import
    # and its registry isolated from the suite and from real persistence files.
    root = Path(__file__).resolve().parents[2]
    environment = dict(os.environ)
    environment.update(REDIS_URI="fake", DATABASE_URI=":memory:", PYTHONPATH=str(root))
    environment.pop("OPENAI_API_KEY", None)
    environment.pop("DEEPSEEK_API_KEY", None)
    code = '''
import asyncio
import socket
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph_api import graph as official
from langgraph_api._factory_utils import classify_factory
from langgraph_api.utils.config import var_child_runnable_config
from src.agent.graphs.main import agent
from src.agent.runtime.inspection import get_inspection_graph

def forbidden(*args, **kwargs):
    raise AssertionError("inspection must not acquire execution resources")

agent.__wrapped__.__globals__["open_workspace_execution"] = forbidden
agent.__wrapped__.__globals__["resolve_logical_scope"] = forbidden
agent.__wrapped__.__globals__["capture_logical_scope"] = forbidden
get_inspection_graph.__globals__["build_agent_graph"].__globals__["load_model_environment"] = forbidden
official.GRAPHS["inspection-fixture"] = agent
classify_factory(agent, "inspection-fixture")

async def main():
    socket.socket.connect = forbidden
    cached = await get_inspection_graph()
    assert cached.store is None and cached.checkpointer is None
    before = repr(cached.config)
    readers = []
    for index in range(2):
        store, saver = InMemoryStore(), InMemorySaver()
        config = {"configurable": {"thread_id": "same-thread"}, "metadata": {"reader": index}}
        async with official.get_graph("inspection-fixture", config, store=store,
                checkpointer=saver, access_context="threads.read") as graph:
            assert graph is not cached
            assert graph.store is store and graph.checkpointer is saver
            request = var_child_runnable_config.get()
            assert request["metadata"]["reader"] == index
            assert request["configurable"]["thread_id"] == "same-thread"
            if index == 0:
                await graph.aupdate_state(config, {"messages": [{"role": "user", "content": "only-first"}]})
                assert len((await graph.aget_state(config)).values["messages"]) == 1
            else:
                assert (await graph.aget_state(config)).values == {}
            readers.append(graph)
        assert var_child_runnable_config.get() is None
    assert readers[0] is not readers[1]
    assert cached.store is None and cached.checkpointer is None
    assert repr(cached.config) == before

asyncio.run(main())
'''
    completed = subprocess.run([sys.executable, "-c", code], cwd=tmp_path,
        env=environment, capture_output=True, text=True, timeout=60)
    assert completed.returncode == 0, completed.stdout + completed.stderr
