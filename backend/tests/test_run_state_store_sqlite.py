import asyncio

from app.state.run_state_store import MessageRecord, RunRecord, RunStateStore, ThreadRecord


def test_run_state_store_sqlite_persists_threads_runs_and_messages(monkeypatch, tmp_path):
    db_path = tmp_path / "runtime-state.sqlite"
    monkeypatch.setenv("RUN_STATE_BACKEND", "sqlite")
    monkeypatch.setenv("RUN_STATE_SQLITE_PATH", str(db_path))

    first_store = RunStateStore()

    async def write_records() -> None:
        await first_store.upsert_thread(
            ThreadRecord(thread_id="th_sqlite", owner_user_id="user-1", title="persisted")
        )
        await first_store.upsert_run(
            RunRecord(run_id="run_sqlite", thread_id="th_sqlite", trace_id="trace-1")
        )
        await first_store.append_thread_message(
            MessageRecord(
                message_id="msg_sqlite",
                thread_id="th_sqlite",
                role="user",
                content="hello sqlite",
            )
        )

    asyncio.run(write_records())

    second_store = RunStateStore()

    async def read_records() -> None:
        threads = await second_store.list_threads(owner_user_id="user-1")
        run = await second_store.get_run(run_id="run_sqlite")
        messages = await second_store.list_thread_messages(thread_id="th_sqlite")

        assert [item.thread_id for item in threads] == ["th_sqlite"]
        assert run is not None
        assert run.thread_id == "th_sqlite"
        assert [item.content for item in messages] == ["hello sqlite"]

    asyncio.run(read_records())
