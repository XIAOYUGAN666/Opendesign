from __future__ import annotations

import pytest

from app.workspace_runtime.environment import (
    WorkspaceRuntimeConfigurationError,
    load_workspace_control_environment,
    load_workspace_runtime_environment,
)


def _environment() -> dict[str, str]:
    return {
        "API_SERVER_URL": "http://127.0.0.1:8124",
        "API_SERVER_AGENT_TOKEN": "agent-api-secret",
        "AGENT_SERVER_URL": "http://127.0.0.1:8123",
        "AGENT_SERVER_RUNTIME_TOKEN": "runtime-secret",
        "E2B_API_KEY": "e2b-secret",
    }


@pytest.mark.parametrize(
    "name,value",
    [
        ("API_SERVER_URL", "https://example.com"),
        ("API_SERVER_AGENT_TOKEN", ""),
        ("AGENT_SERVER_URL", "http://localhost:8123"),
        ("AGENT_SERVER_RUNTIME_TOKEN", ""),
        ("E2B_API_KEY", ""),
    ],
)
def test_runtime_environment_fails_closed_without_echoing_any_secret(
    name: str,
    value: str,
) -> None:
    environment = _environment()
    environment[name] = value

    with pytest.raises(WorkspaceRuntimeConfigurationError) as raised:
        load_workspace_runtime_environment(environment)

    rendered = repr(raised.value)
    assert raised.value.category == "WORKSPACE_RUNTIME_CONFIGURATION_INVALID"
    for secret in ("agent-api-secret", "runtime-secret", "e2b-secret"):
        assert secret not in rendered


def test_runtime_environment_keeps_secrets_repr_safe_and_urls_canonical() -> None:
    environment = load_workspace_runtime_environment(_environment())

    assert environment.api_server_url == "http://127.0.0.1:8124"
    assert environment.agent_server_url == "http://127.0.0.1:8123"
    rendered = repr(environment)
    assert "agent-api-secret" not in rendered
    assert "runtime-secret" not in rendered
    assert "e2b-secret" not in rendered


def test_control_environment_does_not_require_an_e2b_credential() -> None:
    environment = _environment()
    environment.pop("E2B_API_KEY")

    control = load_workspace_control_environment(environment)

    assert control.api_server_url == "http://127.0.0.1:8124"
    assert control.agent_server_url == "http://127.0.0.1:8123"
    assert "agent-api-secret" not in repr(control)
    assert "runtime-secret" not in repr(control)
