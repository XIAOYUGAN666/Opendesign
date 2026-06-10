import json
from pathlib import Path

import pytest

from app.runtime import config as runtime_config
from app.runtime.config import load_settings


def _set_mcp_config_path(monkeypatch, path):
    monkeypatch.setattr(runtime_config, "_BACKEND_MCP_CONFIG_PATH", path)


def test_load_settings_normalizes_mcp_servers(monkeypatch, tmp_path):
    config_path = tmp_path / "mcp.json"
    config_path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "remote_a": {
                        "transport": "streamable_http",
                        "url": "http://127.0.0.1:18000/mcp",
                        "headers": {"Authorization": "Bearer x"},
                        "retries": 4,
                        "timeout_seconds": 11,
                        "backoff_seconds": 0.4,
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    _set_mcp_config_path(monkeypatch, config_path)

    settings = load_settings()

    server = settings.mcp_servers["remote_a"]
    assert server["enabled"] is True
    assert server["retries"] == 4
    assert server["timeout_seconds"] == 11.0
    assert server["backoff_seconds"] == 0.4


def test_load_settings_rejects_invalid_mcp_server_retry(monkeypatch, tmp_path):
    config_path = tmp_path / "mcp.json"
    config_path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "remote_a": {
                        "transport": "streamable_http",
                        "url": "http://127.0.0.1:18000/mcp",
                        "retries": -1,
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    _set_mcp_config_path(monkeypatch, config_path)

    with pytest.raises(RuntimeError):
        load_settings()


def test_load_settings_ignores_legacy_mcp_env_sources(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    custom_path = tmp_path / "custom-mcp.json"
    custom_path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "custom": {
                        "url": "http://127.0.0.1:18000/mcp",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("MCP_CONFIG_PATH", str(custom_path))
    monkeypatch.setenv(
        "MCP_SERVERS_JSON",
        json.dumps(
            {
                "env_server": {
                    "url": "http://127.0.0.1:18001/mcp",
                }
            }
        ),
    )

    settings = load_settings()

    assert settings.mcp_servers == {}


def test_load_settings_reads_backend_mcp_json(monkeypatch, tmp_path):
    config_path = tmp_path / "mcp.json"
    config_path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "remote_docs": {
                        "transport": "http",
                        "url": "https://example.com/mcp",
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
    _set_mcp_config_path(monkeypatch, config_path)

    settings = load_settings()

    remote_docs = settings.mcp_servers["remote_docs"]
    assert remote_docs["transport"] == "http"
    assert remote_docs["url"] == "https://example.com/mcp"
    assert settings.mcp_servers["local_docs"]["transport"] == "stdio"


def test_load_settings_does_not_register_rfem_default(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.setenv("RFEM_MCP_URL", "http://127.0.0.1:8000/mcp")

    settings = load_settings()

    assert settings.mcp_servers == {}
    assert not hasattr(settings, "rfem_mcp_url")


def test_load_settings_normalizes_model_policy(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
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


def test_load_settings_preserves_attachment_capabilities(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.setenv("DEFAULT_MODEL", "mock:assistant")
    monkeypatch.setenv(
        "MODEL_POLICY_JSON",
        json.dumps(
            {
                "attachment_capabilities": {
                    "models": {
                        "mock:assistant": {"image": False, "pdf": False, "text": True},
                        "openai:gpt-4.1": {"image": True, "pdf": True, "text": True},
                    }
                }
            }
        ),
    )

    settings = load_settings()

    assert settings.model_policy["attachment_capabilities"]["models"]["mock:assistant"] == {
        "image": False,
        "pdf": False,
        "text": True,
    }
    assert (
        settings.model_policy["attachment_capabilities"]["models"]["openai:gpt-4.1"]["pdf"]
        is True
    )


def test_load_settings_reads_model_retry_policy(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.setenv("MODEL_RETRY_MAX_RETRIES", "3")
    monkeypatch.setenv("MODEL_RETRY_INITIAL_DELAY_SECONDS", "0.5")
    monkeypatch.setenv("MODEL_RETRY_BACKOFF_FACTOR", "1.5")
    monkeypatch.setenv("MODEL_RETRY_MAX_DELAY_SECONDS", "10")

    settings = load_settings()

    assert settings.model_retry_policy == {
        "max_retries": 3,
        "initial_delay": 0.5,
        "backoff_factor": 1.5,
        "max_delay": 10.0,
    }


def test_load_settings_reads_context_policy(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.setenv(
        "CONTEXT_POLICY_JSON",
        json.dumps(
            {
                "max_messages": 12,
                "keep_head_messages": 2,
                "tool_result_budget_chars": 1000,
                "large_tool_result_threshold_chars": 400,
                "persisted_preview_chars": 80,
                "keep_recent_tool_results": 1,
                "compact_tool_result_min_chars": 30,
                "reactive_tail_messages": 2,
                "max_reactive_compactions": 1,
                "auto_compact_chars": 5000,
                "transcript_dir": ".langgraph_api/context/transcripts",
            }
        ),
    )

    settings = load_settings()

    assert settings.context_policy["max_messages"] == 12
    assert settings.context_policy["keep_head_messages"] == 2
    assert settings.context_policy["tool_result_budget_chars"] == 1000
    assert settings.context_policy["large_tool_result_threshold_chars"] == 400
    assert settings.context_policy["persisted_preview_chars"] == 80
    assert settings.context_policy["keep_recent_tool_results"] == 1
    assert settings.context_policy["compact_tool_result_min_chars"] == 30
    assert settings.context_policy["reactive_tail_messages"] == 2
    assert settings.context_policy["max_reactive_compactions"] == 1
    assert settings.context_policy["auto_compact_chars"] == 5000
    assert Path(settings.context_policy["transcript_dir"]) == (
        runtime_config._REPO_DIR / ".langgraph_api" / "context" / "transcripts"
    )


def test_load_settings_reads_checkpoint_db_path(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    checkpoint_path = tmp_path / "agent.sqlite"
    memory_store_path = tmp_path / "memory.sqlite"
    monkeypatch.setenv("LANGGRAPH_CHECKPOINT_DB", str(checkpoint_path))
    monkeypatch.setenv("LANGGRAPH_MEMORY_STORE_DB", str(memory_store_path))

    settings = load_settings()

    assert settings.checkpoint_db_path == checkpoint_path
    assert settings.memory_store_db_path == memory_store_path


def test_load_settings_reads_task_system_db_path(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    task_system_path = tmp_path / "tasks.sqlite"
    monkeypatch.setenv("OPENDESIGN_TASK_SYSTEM_DB", str(task_system_path))

    settings = load_settings()

    assert settings.task_system_db_path == task_system_path


def test_runtime_config_exposes_attachment_paths(monkeypatch, tmp_path):
    from app.runtime import config as runtime_config

    db_path = tmp_path / "attachments.sqlite"
    storage_root = tmp_path / "attachment-files"
    monkeypatch.setenv("OPENDESIGN_ATTACHMENT_DB", str(db_path))
    monkeypatch.setenv("OPENDESIGN_ATTACHMENT_STORAGE_ROOT", str(storage_root))

    settings = runtime_config.load_settings()

    assert settings.attachment_db_path == db_path
    assert settings.attachment_storage_root == storage_root


def test_runtime_config_defaults_attachment_paths(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.delenv("OPENDESIGN_ATTACHMENT_DB", raising=False)
    monkeypatch.delenv("OPENDESIGN_ATTACHMENT_STORAGE_ROOT", raising=False)

    settings = load_settings()

    assert settings.attachment_db_path == (
        runtime_config._REPO_DIR / ".langgraph_api" / "opendesign-attachments.sqlite"
    )
    assert settings.attachment_storage_root == (
        runtime_config._REPO_DIR / ".langgraph_api" / "attachments"
    )


def test_load_settings_defaults_skills_dir_to_backend_skills(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")

    settings = load_settings()

    assert settings.skills_dir == runtime_config._BACKEND_SKILLS_DIR


def test_load_settings_rejects_skills_dir_outside_backend(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.setenv("OPENDESIGN_SKILLS_DIR", str(tmp_path / "external-skills"))

    with pytest.raises(RuntimeError):
        load_settings()
