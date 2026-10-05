from __future__ import annotations

import os
from secrets import compare_digest
from urllib.parse import urlsplit

from starlette.requests import Request


def bearer_token(authorization: str | None) -> str:
    if not isinstance(authorization, str):
        return ""
    scheme, separator, token = authorization.partition(" ")
    if (
        not separator
        or scheme.lower() != "bearer"
        or not token
        or token != token.strip()
        or " " in token
    ):
        return ""
    return token


def has_control_access(request: Request) -> bool:
    expected_token = os.environ.get("AGENT_SERVER_CONTROL_TOKEN", "")
    configured_url = os.environ.get("AGENT_SERVER_URL", "")
    configured_host = urlsplit(configured_url).netloc
    supplied_host = request.headers.get("host", "")
    return (
        bool(expected_token)
        and bool(configured_host)
        and compare_digest(supplied_host, configured_host)
        and compare_digest(bearer_token(request.headers.get("authorization")), expected_token)
    )


def has_expected_control_host(request: Request) -> bool:
    configured_host = urlsplit(os.environ.get("AGENT_SERVER_URL", "")).netloc
    return bool(configured_host) and compare_digest(
        request.headers.get("host", ""), configured_host
    )


def has_plugin_role(request: Request, role: str) -> bool:
    environment_name = {"host": "AGENT_SERVER_RUNTIME_TOKEN", "ui": "AGENT_SERVER_UI_TOKEN"}.get(role)
    if environment_name is None:
        return False
    expected = os.environ.get(environment_name, "")
    return bool(expected) and compare_digest(bearer_token(request.headers.get("authorization")), expected)


def has_skill_role(request: Request, role: str) -> bool:
    """Skill control is separately scoped even though it uses existing process tokens."""
    environment_name = {"host": "AGENT_SERVER_RUNTIME_TOKEN", "ui": "AGENT_SERVER_UI_TOKEN"}.get(role)
    if environment_name is None:
        return False
    expected = os.environ.get(environment_name, "")
    return bool(expected) and compare_digest(bearer_token(request.headers.get("authorization")), expected)
