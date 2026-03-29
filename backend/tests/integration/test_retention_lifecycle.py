from datetime import datetime, timedelta, timezone

from app.models.assistant_runtime import ASSISTANT_RUNTIME_STORE
from app.runtime.config import SETTINGS
from app.state.retention_lifecycle import run_retention_lifecycle_once


async def _seed_session(*, session_id: str, owner_user_id: str) -> None:
    await ASSISTANT_RUNTIME_STORE.ensure_session(
        session_id=session_id,
        tenant_id="demo-tenant",
        owner_user_id=owner_user_id,
    )
    await ASSISTANT_RUNTIME_STORE.append_message(
        message_id=f"msg_{session_id}",
        session_id=session_id,
        role="user",
        content="retention sample",
        stream_state="completed",
        metadata={},
    )


async def _set_created_at(*, session_id: str, days_ago: int) -> None:
    target = (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat()
    import aiosqlite

    async with aiosqlite.connect(ASSISTANT_RUNTIME_STORE._path) as conn:  # noqa: SLF001
        await conn.execute(
            "UPDATE assistant_sessions SET created_at = ?, updated_at = ? WHERE session_id = ?",
            (target, target, session_id),
        )
        await conn.commit()


def test_retention_lifecycle_and_audit_records(tmp_path) -> None:
    import asyncio

    original_path = ASSISTANT_RUNTIME_STORE._path  # noqa: SLF001
    ASSISTANT_RUNTIME_STORE._path = str((tmp_path / "retention-lifecycle.sqlite").resolve())  # noqa: SLF001

    try:
        async def scenario() -> None:
            await _seed_session(session_id="session_hot", owner_user_id="owner-hot")
            await _seed_session(session_id="session_archive", owner_user_id="owner-archive")
            await _seed_session(session_id="session_delete", owner_user_id="owner-delete")

            await _set_created_at(session_id="session_hot", days_ago=10)
            await _set_created_at(session_id="session_archive", days_ago=SETTINGS.retention_hot_days + 20)
            await _set_created_at(session_id="session_delete", days_ago=SETTINGS.retention_delete_days + 20)

            summary = await run_retention_lifecycle_once(
                hot_days=SETTINGS.retention_hot_days,
                delete_days=SETTINGS.retention_delete_days,
            )

            assert summary["scanned"] == 3
            assert summary["archived"] == 1
            assert summary["deleted"] == 1

            deleted = await ASSISTANT_RUNTIME_STORE.get_session(session_id="session_delete")
            archived = await ASSISTANT_RUNTIME_STORE.get_session(session_id="session_archive")
            hot = await ASSISTANT_RUNTIME_STORE.get_session(session_id="session_hot")

            assert deleted is None
            assert archived is not None
            assert hot is not None

            audits = await ASSISTANT_RUNTIME_STORE.list_retention_audit(limit=20)
            actions = {(item["session_id"], item["action"]) for item in audits}
            assert ("session_archive", "archive") in actions
            assert ("session_delete", "delete") in actions

        asyncio.run(scenario())
    finally:
        ASSISTANT_RUNTIME_STORE._path = original_path  # noqa: SLF001