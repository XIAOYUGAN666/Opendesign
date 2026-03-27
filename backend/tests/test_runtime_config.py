import json

import pytest

from app.runtime.config import load_settings


def test_load_settings_normalizes_mcp_servers(monkeypatch):
    monkeypatch.setenv(
        "MCP_SERVERS_JSON",
        json.dumps(
            {
                "remote_a": {
                    "transport": "streamable_http",
                    "url": "http://127.0.0.1:18000/mcp",
                    "headers": {"Authorization": "Bearer x"},
                    "retries": 4,
                    "timeout_seconds": 11,
                    "backoff_seconds": 0.4,
                }
            }
        ),
    )

    settings = load_settings()

    server = settings.mcp_servers["remote_a"]
    assert server["enabled"] is True
    assert server["retries"] == 4
    assert server["timeout_seconds"] == 11.0
    assert server["backoff_seconds"] == 0.4


def test_load_settings_rejects_invalid_mcp_server_retry(monkeypatch):
    monkeypatch.setenv(
        "MCP_SERVERS_JSON",
        json.dumps(
            {
                "remote_a": {
                    "transport": "streamable_http",
                    "url": "http://127.0.0.1:18000/mcp",
                    "retries": -1,
                }
            }
        ),
    )

    with pytest.raises(RuntimeError):
        load_settings()


def test_load_settings_normalizes_model_policy(monkeypatch):
    monkeypatch.setenv("DEFAULT_MODEL", "mock:primary")
    monkeypatch.setenv(
        "MODEL_ROUTER_JSON",
        json.dumps(
            {
                "complex_model": "mock:complex",
                "fallback_models": ["mock:backup"],
                "complexity": {
                    "input_chars_threshold": 80,
                    "tool_results_threshold": 3,
                    "tool_calls_threshold": 2,
                },
            }
        ),
    )

    settings = load_settings()

    assert settings.model_policy["default_model"] == "mock:primary"
    assert settings.model_policy["complex_model"] == "mock:complex"
    assert "mock:backup" in settings.model_policy["fallback_models"]
    assert "mock:primary" in settings.model_policy["fallback_models"]
    assert settings.model_policy["complexity"]["input_chars_threshold"] == 80
