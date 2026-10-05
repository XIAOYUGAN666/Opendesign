from __future__ import annotations

from dataclasses import dataclass
from secrets import compare_digest
from typing import Annotated, Literal

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import SecretStr

from src.infrastructure.config.settings import Settings, get_settings
from src.modules.common.exceptions import ApiAuthenticationRequired, ApiAuthorizationDenied

PrincipalName = Literal["public", "tauri-internal", "agent-internal"]
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True, slots=True)
class Principal:
    name: PrincipalName


def _as_secret_value(token: str | SecretStr | None) -> str | None:
    if isinstance(token, SecretStr):
        return token.get_secret_value()
    return token


def authenticate(
    expected_principal: PrincipalName,
    token: str | SecretStr | None,
    settings: Settings,
) -> Principal:
    supplied_token = _as_secret_value(token)
    if not supplied_token:
        raise ApiAuthenticationRequired()

    principal_tokens: dict[PrincipalName, str] = {
        "public": settings.api_server_public_token.get_secret_value(),
        "tauri-internal": settings.api_server_tauri_token.get_secret_value(),
        "agent-internal": settings.api_server_agent_token.get_secret_value(),
    }
    matches = {
        principal: compare_digest(supplied_token, token)
        for principal, token in principal_tokens.items()
    }
    if matches[expected_principal]:
        return Principal(name=expected_principal)
    if any(matches[principal] for principal in principal_tokens if principal != expected_principal):
        raise ApiAuthorizationDenied()
    raise ApiAuthenticationRequired()


def _credential_token(credentials: HTTPAuthorizationCredentials | None) -> str | None:
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    return credentials.credentials


async def require_public_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Principal:
    return authenticate("public", _credential_token(credentials), settings)


async def require_tauri_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Principal:
    return authenticate("tauri-internal", _credential_token(credentials), settings)


async def require_agent_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Principal:
    return authenticate("agent-internal", _credential_token(credentials), settings)
