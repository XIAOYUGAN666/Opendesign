from __future__ import annotations

import hashlib
import os
import time
from collections import defaultdict, deque
from dataclasses import dataclass

from fastapi import Header, HTTPException, status

from app.core.errors import RATE_LIMITED, raise_http_error


@dataclass(slots=True)
class AuthContext:
    tenant_id: str
    client_id: str
    user_id: str
    key_fingerprint: str


_tenant_hits: dict[str, deque[float]] = defaultdict(deque)
_client_hits: dict[str, deque[float]] = defaultdict(deque)


def reset_api_key_rate_limits_for_tests() -> None:
    _tenant_hits.clear()
    _client_hits.clear()


def _enforce_qps(*, key: str, limit: int, bucket: dict[str, deque[float]]) -> None:
    if limit <= 0:
        return
    now = time.monotonic()
    hits = bucket[key]
    while hits and now - hits[0] > 1.0:
        hits.popleft()
    if len(hits) >= limit:
        raise_http_error(RATE_LIMITED, message="请求过于频繁，请稍后再试")
    hits.append(now)


def _hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _read_env(primary: str, fallback: str | None = None, default: str = "") -> str:
    value = os.getenv(primary, "").strip()
    if value:
        return value
    if fallback:
        value = os.getenv(fallback, "").strip()
        if value:
            return value
    return default


async def require_api_key(
    authorization: str | None = Header(default=None),
    x_tenant_id: str | None = Header(default=None),
    x_client_id: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> AuthContext:
    """多租户 API key 鉴权入口。

    MVP 约定：
    - Header 中必须携带 tenant/client
    - 仅校验 Bearer token 是否与环境变量一致
    - scope 从环境变量读取，后续将替换为数据库凭据
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHORIZED", "message": "缺少或非法 Authorization"},
        )

    if not x_tenant_id or not x_client_id or not x_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "INVALID_REQUEST",
                "message": "缺少 X-Tenant-Id / X-Client-Id / X-User-Id",
            },
        )

    token = authorization.replace("Bearer ", "", 1).strip()
    expected = _read_env("CHAT_API_KEY", "AGENT_API_KEY", "dev-local-key")
    if token != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "UNAUTHORIZED", "message": "API key 无效"},
        )

    allowed_tenant = _read_env("CHAT_ALLOWED_TENANT", "AGENT_ALLOWED_TENANT")
    allowed_client = _read_env("CHAT_ALLOWED_CLIENT", "AGENT_ALLOWED_CLIENT")
    if allowed_tenant and x_tenant_id != allowed_tenant:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "TENANT_SCOPE_CONFLICT", "message": "租户范围不匹配"},
        )
    if allowed_client and x_client_id != allowed_client:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "FORBIDDEN_SCOPE", "message": "调用方范围不匹配"},
        )

    # 基础限流：按租户和租户+调用方双维度限制。
    tenant_limit = int(_read_env("CHAT_QPS_LIMIT_TENANT", "AGENT_QPS_LIMIT_TENANT", "60"))
    client_limit = int(_read_env("CHAT_QPS_LIMIT_CLIENT", "AGENT_QPS_LIMIT_CLIENT", "20"))
    _enforce_qps(key=x_tenant_id, limit=tenant_limit, bucket=_tenant_hits)
    _enforce_qps(key=f"{x_tenant_id}:{x_client_id}", limit=client_limit, bucket=_client_hits)

    return AuthContext(
        tenant_id=x_tenant_id,
        client_id=x_client_id,
        user_id=x_user_id,
        key_fingerprint=_hash_key(token),
    )
