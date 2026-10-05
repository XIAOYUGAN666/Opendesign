from __future__ import annotations

import pytest

from src.infrastructure.auth.principals import (
    ApiAuthenticationRequired,
    ApiAuthorizationDenied,
    authenticate,
)
from tests.unit.infrastructure.test_settings import make_settings


def test_public_token_cannot_use_internal_principal() -> None:
    settings = make_settings()

    with pytest.raises(ApiAuthorizationDenied):
        authenticate("public", settings.api_server_tauri_token, settings)


def test_internal_token_cannot_use_public_principal() -> None:
    settings = make_settings()

    with pytest.raises(ApiAuthorizationDenied):
        authenticate("tauri-internal", settings.api_server_public_token, settings)


def test_agent_token_cannot_use_a_public_or_tauri_principal() -> None:
    settings = make_settings()

    with pytest.raises(ApiAuthorizationDenied):
        authenticate("public", settings.api_server_agent_token, settings)

    with pytest.raises(ApiAuthorizationDenied):
        authenticate("tauri-internal", settings.api_server_agent_token, settings)


def test_public_and_tauri_tokens_cannot_use_agent_principal() -> None:
    settings = make_settings()

    with pytest.raises(ApiAuthorizationDenied):
        authenticate("agent-internal", settings.api_server_public_token, settings)

    with pytest.raises(ApiAuthorizationDenied):
        authenticate("agent-internal", settings.api_server_tauri_token, settings)


@pytest.mark.parametrize("token", [None, "", "wrong-token"])
def test_missing_or_invalid_token_is_not_authenticated(token: str | None) -> None:
    with pytest.raises(ApiAuthenticationRequired):
        authenticate("public", token, make_settings())


def test_matching_token_returns_only_its_scoped_principal() -> None:
    settings = make_settings()

    principal = authenticate("public", settings.api_server_public_token, settings)

    assert principal.name == "public"


def test_matching_agent_token_returns_only_agent_principal() -> None:
    settings = make_settings()

    principal = authenticate("agent-internal", settings.api_server_agent_token, settings)

    assert principal.name == "agent-internal"
