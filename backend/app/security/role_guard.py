from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from fastapi import Depends, Header

from app.core.errors import FORBIDDEN_SCOPE, INVALID_REQUEST, NON_RETRYABLE_PERMISSION, raise_http_error
from app.telemetry.audit import AUDIT_LOGGER


class UserRole(str, Enum):
    user = "user"
    admin = "admin"


@dataclass(slots=True)
class RoleContext:
    user_id: str
    role: UserRole


def _parse_role(value: str | None) -> UserRole:
    normalized = (value or "user").strip().lower()
    if normalized == UserRole.admin.value:
        return UserRole.admin
    if normalized == UserRole.user.value:
        return UserRole.user
    raise_http_error(INVALID_REQUEST, message=f"不支持的角色: {value}")


async def resolve_role_context(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    x_role: str | None = Header(default="user", alias="X-Role"),
) -> RoleContext:
    user_id = (x_user_id or "").strip()
    if not user_id:
        raise_http_error(INVALID_REQUEST, message="缺少 X-User-Id")
    return RoleContext(user_id=user_id, role=_parse_role(x_role))


def ensure_role(*, context: RoleContext, required: UserRole) -> None:
    if required == UserRole.user:
        return
    if context.role != required:
        raise_http_error(FORBIDDEN_SCOPE, message=f"需要角色 {required.value}")


def require_role(required: UserRole):
    async def _dependency(context: RoleContext = Depends(resolve_role_context)) -> RoleContext:
        ensure_role(context=context, required=required)
        return context

    return _dependency


def require_admin(context: RoleContext) -> None:
    ensure_role(context=context, required=UserRole.admin)


def enforce_admin_management_access(*, context: RoleContext, target_id: str) -> None:
    if context.role == UserRole.admin:
        return
    AUDIT_LOGGER.write(
        actor_id=context.user_id,
        actor_role=context.role.value,
        action="admin.access.denied",
        target_type="admin_api",
        target_id=target_id,
        result="fail",
        details={
            "required_role": UserRole.admin.value,
            "actual_role": context.role.value,
        },
    )
    raise_http_error(NON_RETRYABLE_PERMISSION)
