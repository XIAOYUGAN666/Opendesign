import json

import pytest

from app.platform import config as settings_module
from app.platform.config import load_settings


def _set_mcp_config_path(monkeypatch, path):
    monkeypatch.setattr(settings_module, "_BACKEND_MCP_CONFIG_PATH", path)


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


def test_load_settings_reads_default_model_only(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.setenv("DEFAULT_MODEL", "mock:primary")

    settings = load_settings()

    assert settings.default_model == "mock:primary"


def test_load_settings_preserves_attachment_capabilities(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.setenv("DEFAULT_MODEL", "openai:gpt-5.4-mini")
    monkeypatch.setenv(
        "OPENDESIGN_ATTACHMENT_CAPABILITIES_JSON",
        json.dumps(
            {
                "models": {
                    "openai:gpt-5.4-mini": {"image": False, "pdf": False, "text": True},
                    "openai:gpt-4.1": {"image": True, "pdf": True, "text": True},
                }
            }
        ),
    )

    settings = load_settings()

    assert settings.attachment_capabilities["models"]["openai:gpt-5.4-mini"] == {
        "image": False,
        "pdf": False,
        "text": True,
    }
    assert settings.attachment_capabilities["models"]["openai:gpt-4.1"]["pdf"] is True


def test_load_settings_rejects_empty_default_model(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.setenv("DEFAULT_MODEL", "  ")

    with pytest.raises(RuntimeError, match="DEFAULT_MODEL"):
        load_settings()


def test_load_settings_reads_checkpoint_db_path(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    checkpoint_path = tmp_path / "agent.sqlite"
    memory_store_path = tmp_path / "memory.sqlite"
    monkeypatch.setenv("LANGGRAPH_CHECKPOINT_DB", str(checkpoint_path))
    monkeypatch.setenv("LANGGRAPH_MEMORY_STORE_DB", str(memory_store_path))

    settings = load_settings()

    assert settings.checkpoint_db_path == checkpoint_path
    assert settings.memory_store_db_path == memory_store_path


def test_runtime_config_exposes_attachment_paths(monkeypatch, tmp_path):
    db_path = tmp_path / "attachments.sqlite"
    storage_root = tmp_path / "attachment-files"
    monkeypatch.setenv("OPENDESIGN_ATTACHMENT_DB", str(db_path))
    monkeypatch.setenv("OPENDESIGN_ATTACHMENT_STORAGE_ROOT", str(storage_root))

    settings = settings_module.load_settings()

    assert settings.attachment_db_path == db_path
    assert settings.attachment_storage_root == storage_root


def test_runtime_config_defaults_attachment_paths(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.delenv("OPENDESIGN_ATTACHMENT_DB", raising=False)
    monkeypatch.delenv("OPENDESIGN_ATTACHMENT_STORAGE_ROOT", raising=False)

    settings = load_settings()

    assert settings.attachment_db_path == (
        settings_module._REPO_DIR / ".langgraph_api" / "opendesign-attachments.sqlite"
    )
    assert settings.attachment_storage_root == (
        settings_module._REPO_DIR / ".langgraph_api" / "attachments"
    )


def test_settings_exposes_generic_knowledge_paths(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.setenv("OPENDESIGN_KNOWLEDGE_STORAGE_ROOT", str(tmp_path / "knowledge-files"))
    monkeypatch.setenv("OPENDESIGN_KNOWLEDGE_VECTORSTORE_PATH", str(tmp_path / "knowledge-vector"))
    monkeypatch.setenv("OPENDESIGN_KNOWLEDGE_EMBEDDING_MODEL", "text-embedding-3-small")

    settings = load_settings()

    assert settings.knowledge_storage_root == tmp_path / "knowledge-files"
    assert settings.knowledge_vectorstore_path == tmp_path / "knowledge-vector"
    assert settings.knowledge_embedding_model == "text-embedding-3-small"


def test_load_settings_defaults_skills_dir_to_backend_skills(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")

    settings = load_settings()

    assert settings.skills_dir == settings_module._BACKEND_SKILLS_DIR


def test_load_settings_rejects_skills_dir_outside_backend(monkeypatch, tmp_path):
    _set_mcp_config_path(monkeypatch, tmp_path / "missing-mcp.json")
    monkeypatch.setenv("OPENDESIGN_SKILLS_DIR", str(tmp_path / "external-skills"))

    with pytest.raises(RuntimeError):
        load_settings()
