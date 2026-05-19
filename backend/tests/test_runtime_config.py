import json

import pytest

from app.runtime.config import load_settings


def _disable_local_mcp_json(monkeypatch):
    monkeypatch.setenv("MCP_CONFIG_PATH", "missing-mcp-for-tests.json")


def test_load_settings_normalizes_mcp_servers(monkeypatch):
    _disable_local_mcp_json(monkeypatch)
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
    _disable_local_mcp_json(monkeypatch)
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


def test_load_settings_does_not_create_tavily_server_from_env(monkeypatch):
    _disable_local_mcp_json(monkeypatch)
    monkeypatch.setenv("MCP_SERVERS_JSON", "{}")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test-key")

    settings = load_settings()

    assert settings.mcp_servers == {}


def test_explicit_mcp_servers_json_overrides_tavily_env(monkeypatch):
    _disable_local_mcp_json(monkeypatch)
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test-key")
    monkeypatch.setenv(
        "MCP_SERVERS_JSON",
        json.dumps(
            {
                "web_research": {
                    "transport": "http",
                    "url": "http://127.0.0.1:18000/mcp",
                    "tool": "custom_search",
                }
            }
        ),
    )

    settings = load_settings()

    server = settings.mcp_servers["web_research"]
    assert server["url"] == "http://127.0.0.1:18000/mcp"
    assert server["tool"] == "custom_search"


def test_load_settings_reads_mcp_json_when_env_json_empty(monkeypatch, tmp_path):
    config_path = tmp_path / "mcp.json"
    config_path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "web_research": {
                        "url": "https://mcp.tavily.com/mcp/?tavilyApiKey=${TAVILY_API_KEY}",
                        "tool": "tavily_search",
                    },
                    "local_docs": {
                        "command": "python",
                        "args": ["server.py"],
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("MCP_CONFIG_PATH", str(config_path))
    monkeypatch.setenv("MCP_SERVERS_JSON", "{}")
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-file-key")

    settings = load_settings()

    web_research = settings.mcp_servers["web_research"]
    assert web_research["transport"] == "http"
    assert web_research["url"] == "https://mcp.tavily.com/mcp/?tavilyApiKey=tvly-file-key"
    assert settings.mcp_servers["local_docs"]["transport"] == "stdio"


def test_load_settings_normalizes_model_policy(monkeypatch):
    _disable_local_mcp_json(monkeypatch)
    monkeypatch.setenv("DEFAULT_MODEL", "mock:primary")
    monkeypatch.setenv(
        "MODEL_POLICY_JSON",
        json.dumps(
            {
                "complex_model": "mock:complex",
                "fallback_models": ["mock:backup"],
                "model_params": {
                    "default": {"temperature": 0},
                    "deepseek": {"timeout": 20},
                },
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
    assert settings.model_policy["model_params"]["default"]["temperature"] == 0
    assert settings.model_policy["complexity"]["input_chars_threshold"] == 80


def test_load_settings_reads_model_retry_policy(monkeypatch):
    _disable_local_mcp_json(monkeypatch)
    monkeypatch.setenv("MODEL_RETRY_MAX_RETRIES", "3")
    monkeypatch.setenv("MODEL_RETRY_INITIAL_DELAY_SECONDS", "0.5")
    monkeypatch.setenv("MODEL_RETRY_BACKOFF_FACTOR", "1.5")
    monkeypatch.setenv("MODEL_RETRY_MAX_DELAY_SECONDS", "10")
    monkeypatch.setenv("AGENT_STRUCTURED_OUTPUT_ENABLED", "false")

    settings = load_settings()

    assert settings.model_retry_policy == {
        "max_retries": 3,
        "initial_delay": 0.5,
        "backoff_factor": 1.5,
        "max_delay": 10.0,
    }
    assert settings.structured_output_enabled is False
