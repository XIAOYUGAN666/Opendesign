from __future__ import annotations

from datetime import UTC, datetime, timedelta

from src.modules.workspaces.service import is_workspace_intent_expired


def test_workspace_intent_expiry_includes_the_exact_expiry_boundary() -> None:
    expires_at = datetime(2026, 9, 9, 12, 0, tzinfo=UTC)

    assert not is_workspace_intent_expired(expires_at, expires_at - timedelta(microseconds=1))
    assert is_workspace_intent_expired(expires_at, expires_at)
    assert is_workspace_intent_expired(expires_at, expires_at + timedelta(microseconds=1))
