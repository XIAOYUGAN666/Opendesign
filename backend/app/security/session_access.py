from __future__ import annotations

from datetime import datetime, timezone

from app.core.errors import FORBIDDEN_SCOPE, raise_http_error
from app.security.api_key_auth import AuthContext


def _parse_grant_until(raw: str) -> datetime:
    value = raw.strip()
    if not value:
        raise ValueError("empty grant")
    # Accept ISO-8601 with trailing Z.
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def assert_session_access(
    *,
    ctx: AuthContext,
    owner_user_id: str,
    admin_grant_until: str | None,
) -> None:
    owner = owner_user_id.strip()
    if not owner:
        raise_http_error(FORBIDDEN_SCOPE, message="会话缺少所有者，拒绝访问")

    if ctx.user_id == owner:
        return

    if "agent:admin" not in ctx.scopes:
        raise_http_error(FORBIDDEN_SCOPE, message="非会话所有者，且不具备管理员访问 scope")

    if not admin_grant_until:
        raise_http_error(FORBIDDEN_SCOPE, message="管理员访问缺少临时授权过期时间")

    try:
        grant_until = _parse_grant_until(admin_grant_until)
    except ValueError as exc:
        raise_http_error(FORBIDDEN_SCOPE, message=f"管理员临时授权时间格式非法: {exc}")

    if datetime.now(timezone.utc) > grant_until:
        raise_http_error(FORBIDDEN_SCOPE, message="管理员临时授权已过期")
