from __future__ import annotations

from fastapi import HTTPException, status

from app.security.api_key_auth import AuthContext


def require_scope(ctx: AuthContext, scope: str) -> None:
    """校验当前调用方是否具备指定 scope。"""
    if scope in ctx.scopes:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"code": "FORBIDDEN_SCOPE", "message": f"缺少 scope: {scope}"},
    )


def assert_task_access(*, ctx: AuthContext, tenant_id: str, client_id: str) -> None:
    """任务级访问控制：必须租户和调用方双匹配。"""
    if ctx.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "TENANT_SCOPE_CONFLICT", "message": "跨租户访问被拒绝"},
        )
    if ctx.client_id != client_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "FORBIDDEN_SCOPE", "message": "调用方无权访问该任务"},
        )
