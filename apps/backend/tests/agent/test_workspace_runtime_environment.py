from __future__ import annotations

import pytest

from src.agent.workspace.environment import (
    WorkspaceRuntimeConfigurationError,
    load_workspace_control_environment,
)


def _environment() -> dict[str, str]:
    return {
        "API_SERVER_URL": "http://127.0.0.1:8124",
        "API_SERVER_AGENT_TOKEN": "agent-api-secret",
        "AGENT_SERVER_URL": "http://127.0.0.1:8123",
        "AGENT_SERVER_RUNTIME_TOKEN": "runtime-secret",
    }


@pytest.mark.parametrize(
    "name,value",
    [
        ("API_SERVER_URL", "https://example.com"),
        ("API_SERVER_AGENT_TOKEN", ""),
        ("AGENT_SERVER_URL", "http://localhost:8123"),
        ("AGENT_SERVER_RUNTIME_TOKEN", ""),
    ],
)
def test_runtime_environment_fails_closed_without_echoing_any_secret(
    name: str,
    value: str,
) -> None:
    environment = _environment()
    environment[name] = value

    with pytest.raises(WorkspaceRuntimeConfigurationError) as raised:
        load_workspace_control_environment(environment)

    rendered = repr(raised.value)
    assert raised.value.category == "WORKSPACE_RUNTIME_CONFIGURATION_INVALID"
    for secret in ("agent-api-secret", "runtime-secret"):
        assert secret not in rendered


def test_runtime_environment_keeps_secrets_repr_safe_and_urls_canonical() -> None:
    environment = load_workspace_control_environment(_environment())

    assert environment.api_server_url == "http://127.0.0.1:8124"
    assert environment.agent_server_url == "http://127.0.0.1:8123"
    rendered = repr(environment)
    assert "agent-api-secret" not in rendered
    assert "runtime-secret" not in rendered
