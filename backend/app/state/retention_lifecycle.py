from __future__ import annotations

from datetime import datetime

from app.models.assistant_runtime import ASSISTANT_RUNTIME_STORE
from app.state.retention_policy import build_retention_policy


def _parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value)


async def run_retention_lifecycle_once(*, hot_days: int, delete_days: int) -> dict[str, int]:
    policy = build_retention_policy(hot_days=hot_days, delete_days=delete_days)
    sessions = await ASSISTANT_RUNTIME_STORE.list_sessions(limit=5000)

    archived = 0
    deleted = 0
    for session in sessions:
        tier = policy.classify_tier(_parse_iso(session.created_at))
        if tier == "archive":
            archived += 1
            await ASSISTANT_RUNTIME_STORE.append_retention_audit(
                session_id=session.session_id,
                tenant_id=session.tenant_id,
                action="archive",
                details={
                    "created_at": session.created_at,
                    "expires_at": policy.expires_at(_parse_iso(session.created_at)).isoformat(),
                },
            )
            continue

        if tier == "delete":
            deleted += 1
            await ASSISTANT_RUNTIME_STORE.append_retention_audit(
                session_id=session.session_id,
                tenant_id=session.tenant_id,
                action="delete",
                details={
                    "created_at": session.created_at,
                    "expires_at": policy.expires_at(_parse_iso(session.created_at)).isoformat(),
                },
            )
            await ASSISTANT_RUNTIME_STORE.delete_session(session_id=session.session_id)

    return {
        "scanned": len(sessions),
        "archived": archived,
        "deleted": deleted,
    }