import asyncio

from app.state.store import RunStateStore


async def _exercise_store(store: RunStateStore, thread_id: str):
    payload = {
        "graph_id": "design",
        "model": "mock:assistant",
        "user_input": "继续执行",
        "tool_calls": [],
    }
    await store.save_pending(thread_id=thread_id, payload=payload)
    loaded = await store.load_pending(thread_id=thread_id)
    await store.clear_pending(thread_id=thread_id)
    cleared = await store.load_pending(thread_id=thread_id)
    return loaded, cleared


def test_run_state_store_memory_backend(monkeypatch):
    monkeypatch.setenv("RUN_STATE_BACKEND", "memory")
    store = RunStateStore()

    loaded, cleared = asyncio.run(_exercise_store(store, thread_id="thread-memory"))

    assert loaded is not None
    assert loaded["graph_id"] == "design"
    assert cleared is None


def test_run_state_store_sqlite_backend(monkeypatch, tmp_path):
    monkeypatch.setenv("RUN_STATE_BACKEND", "sqlite")
    monkeypatch.setenv("RUN_STATE_SQLITE_PATH", str(tmp_path / "runtime-state.sqlite"))
    store = RunStateStore()

    loaded, cleared = asyncio.run(_exercise_store(store, thread_id="thread-sqlite"))

    assert loaded is not None
    assert loaded["model"] == "mock:assistant"
    assert cleared is None
