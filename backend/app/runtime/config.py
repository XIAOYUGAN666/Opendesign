from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_DEFAULT_MODEL_POLICY: dict[str, Any] = {
    "default_model": "mock:assistant",
    "complex_model": "mock:assistant",
    "fallback_models": ["mock:assistant"],
    "complexity": {
        "input_chars_threshold": 120,
        "tool_results_threshold": 2,
        "tool_calls_threshold": 2,
    },
}
_DEFAULT_CONTEXT_POLICY: dict[str, Any] = {
    "max_messages": 50,
    "keep_head_messages": 3,
    "tool_result_budget_chars": 200_000,
    "large_tool_result_threshold_chars": 30_000,
    "persisted_preview_chars": 2_000,
    "keep_recent_tool_results": 3,
    "compact_tool_result_min_chars": 120,
    "reactive_tail_messages": 5,
    "max_reactive_compactions": 1,
    "auto_compact_chars": 120_000,
}

_MCP_CONTROL_KEYS = {"enabled", "retries", "timeout_seconds", "backoff_seconds"}
_BACKEND_DIR = Path(__file__).resolve().parents[2]
_REPO_DIR = _BACKEND_DIR.parent
_BACKEND_MCP_CONFIG_PATH = _BACKEND_DIR / "mcp.json"
_BACKEND_SKILLS_DIR = _BACKEND_DIR / "skills"


@dataclass(slots=True)
class AppSettings:
    default_model: str
    checkpoint_db_path: Path
    memory_store_db_path: Path
    admin_db_path: Path
    task_system_db_path: Path
    background_task_db_path: Path
    team_db_path: Path
    attachment_db_path: Path
    attachment_storage_root: Path
    dlubal_knowledge_root: Path
    dlubal_vectorstore_path: Path
    embedding_model: str
    mcp_servers: dict[str, dict[str, Any]]
    mcp_config_path: Path
    model_policy: dict[str, Any]
    model_retry_policy: dict[str, Any]
    model_auto_fallback: bool
    context_policy: dict[str, Any]
    skills_dir: Path


def _load_bool_env(var_name: str, default: bool) -> bool:
    raw = os.getenv(var_name, str(default)).strip().lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError(f"{var_name} 必须是布尔值")


def _load_int_env(var_name: str, default: int, *, min_value: int) -> int:
    raw = os.getenv(var_name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{var_name} 必须是整数") from exc
    if value < min_value:
        raise RuntimeError(f"{var_name} 必须 >= {min_value}")
    return value


def _load_json_env(var_name: str) -> dict[str, Any]:
    raw = os.getenv(var_name, "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{var_name} 不是合法 JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError(f"{var_name} 必须是 JSON 对象")
    return parsed


def _load_backend_scoped_path(var_name: str, default: Path) -> Path:
    raw = os.getenv(var_name, "").strip()
    path = Path(raw) if raw else default
    if not path.is_absolute():
        if path.parts and path.parts[0].lower() == "backend":
            path = _REPO_DIR / path
        else:
            path = _BACKEND_DIR / path
    resolved = path.resolve()
    backend_root = _BACKEND_DIR.resolve()
    try:
        resolved.relative_to(backend_root)
    except ValueError as exc:
        raise RuntimeError(f"{var_name} 必须位于 backend 目录内") from exc
    return resolved


def mcp_config_path() -> Path:
    raw = os.getenv("OPENDESIGN_MCP_CONFIG_PATH", "").strip()
    if not raw:
        return _BACKEND_MCP_CONFIG_PATH
    path = Path(raw)
    if not path.is_absolute():
        path = _REPO_DIR / path
    return path.resolve()


def _load_mcp_servers_from_file(path: Path | None = None) -> dict[str, Any]:
    path = path or mcp_config_path()
    if not path.exists():
        return {}
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{path} 不是合法 MCP JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError(f"{path} 必须是 JSON 对象")

    raw_servers = parsed.get("mcpServers", parsed.get("servers", parsed))
    if not isinstance(raw_servers, dict):
        raise RuntimeError(f"{path} 的 mcpServers 必须是 JSON 对象")
    return raw_servers


def load_mcp_servers_config(path: Path | None = None) -> dict[str, dict[str, Any]]:
    return _normalize_mcp_servers(_load_mcp_servers_from_file(path))


def _normalize_mcp_servers(raw_servers: dict[str, Any]) -> dict[str, dict[str, Any]]:
    normalized: dict[str, dict[str, Any]] = {}

    for server_name, raw_config in raw_servers.items():
        name = str(server_name).strip()
        if not name:
            raise RuntimeError("MCP 配置包含空 server 名称")
        if not isinstance(raw_config, dict):
            raise RuntimeError(f"MCP server={name} 配置必须是 JSON 对象")

        config = dict(raw_config)
        if "transport" not in config:
            if "command" in config:
                config["transport"] = "stdio"
            elif "url" in config:
                config["transport"] = "http"
        enabled = bool(config.get("enabled", True))

        retries_raw = config.get("retries", 2)
        timeout_raw = config.get("timeout_seconds", 20.0)
        backoff_raw = config.get("backoff_seconds", 0.2)

        try:
            retries = int(retries_raw)
            timeout_seconds = float(timeout_raw)
            backoff_seconds = float(backoff_raw)
        except (TypeError, ValueError) as exc:
            raise RuntimeError(f"MCP server={name} 的重试或超时参数不合法") from exc

        if retries < 0:
            raise RuntimeError(f"MCP server={name} retries 不能小于 0")
        if timeout_seconds <= 0:
            raise RuntimeError(f"MCP server={name} timeout_seconds 必须大于 0")
        if backoff_seconds < 0:
            raise RuntimeError(f"MCP server={name} backoff_seconds 不能小于 0")

        # 标准化控制参数，便于网关读取；其他字段保持原样用于 MCP client。
        config["enabled"] = enabled
        config["retries"] = retries
        config["timeout_seconds"] = timeout_seconds
        config["backoff_seconds"] = backoff_seconds

        # 避免控制参数与外部 client 字段冲突时形态不一致。
        for key in list(config.keys()):
            if key in _MCP_CONTROL_KEYS:
                continue
            if config[key] is None:
                del config[key]

        normalized[name] = config

    return normalized


def _normalize_model_policy(raw_policy: dict[str, Any], default_model: str) -> dict[str, Any]:
    policy = dict(_DEFAULT_MODEL_POLICY)
    policy["default_model"] = default_model
    policy["complex_model"] = default_model
    policy["fallback_models"] = [default_model]

    raw_complexity = raw_policy.get("complexity", {})
    if not isinstance(raw_complexity, dict):
        raw_complexity = {}
    complexity = dict(_DEFAULT_MODEL_POLICY["complexity"])
    complexity.update(raw_complexity)

    raw_default = str(raw_policy.get("default_model", default_model)).strip() or default_model
    raw_complex = str(raw_policy.get("complex_model", raw_default)).strip() or raw_default

    raw_fallbacks = raw_policy.get("fallback_models", [raw_default])
    if not isinstance(raw_fallbacks, list):
        raise RuntimeError("MODEL_POLICY_JSON.fallback_models 必须是数组")

    fallback_models: list[str] = []
    for item in raw_fallbacks:
        name = str(item).strip()
        if name and name not in fallback_models:
            fallback_models.append(name)

    if raw_complex not in fallback_models:
        fallback_models.append(raw_complex)
    if raw_default not in fallback_models:
        fallback_models.append(raw_default)

    try:
        complexity["input_chars_threshold"] = int(complexity.get("input_chars_threshold", 120))
        complexity["tool_results_threshold"] = int(complexity.get("tool_results_threshold", 2))
        complexity["tool_calls_threshold"] = int(complexity.get("tool_calls_threshold", 2))
    except (TypeError, ValueError) as exc:
        raise RuntimeError("MODEL_POLICY_JSON.complexity 参数非法") from exc

    policy["default_model"] = raw_default
    policy["complex_model"] = raw_complex
    policy["fallback_models"] = fallback_models
    policy["complexity"] = complexity
    raw_model_params = raw_policy.get("model_params", {})
    if raw_model_params and not isinstance(raw_model_params, dict):
        raise RuntimeError("MODEL_POLICY_JSON.model_params 必须是 JSON 对象")
    policy["model_params"] = raw_model_params if isinstance(raw_model_params, dict) else {}
    raw_attachment_capabilities = raw_policy.get("attachment_capabilities", {})
    if raw_attachment_capabilities and not isinstance(raw_attachment_capabilities, dict):
        raise RuntimeError("MODEL_POLICY_JSON.attachment_capabilities 必须是 JSON 对象")
    policy["attachment_capabilities"] = (
        raw_attachment_capabilities if isinstance(raw_attachment_capabilities, dict) else {}
    )
    return policy


def _load_float_env(var_name: str, default: float, *, min_value: float) -> float:
    raw = os.getenv(var_name, str(default)).strip()
    try:
        value = float(raw)
    except ValueError as exc:
        raise RuntimeError(f"{var_name} 必须是数字") from exc
    if value < min_value:
        raise RuntimeError(f"{var_name} 必须 >= {min_value}")
    return value


def _load_model_retry_policy() -> dict[str, Any]:
    return {
        "max_retries": _load_int_env("MODEL_RETRY_MAX_RETRIES", 2, min_value=0),
        "initial_delay": _load_float_env("MODEL_RETRY_INITIAL_DELAY_SECONDS", 1.0, min_value=0.0),
        "backoff_factor": _load_float_env("MODEL_RETRY_BACKOFF_FACTOR", 2.0, min_value=0.0),
        "max_delay": _load_float_env("MODEL_RETRY_MAX_DELAY_SECONDS", 60.0, min_value=0.0),
    }


def _normalize_context_policy(raw_policy: dict[str, Any], repo_dir: Path) -> dict[str, Any]:
    policy = dict(_DEFAULT_CONTEXT_POLICY)
    policy.update(raw_policy)

    min_values = {
        "max_messages": 1,
        "keep_head_messages": 0,
        "tool_result_budget_chars": 1,
        "large_tool_result_threshold_chars": 1,
        "persisted_preview_chars": 0,
        "keep_recent_tool_results": 0,
        "compact_tool_result_min_chars": 0,
        "reactive_tail_messages": 0,
        "max_reactive_compactions": 0,
        "auto_compact_chars": 1,
    }
    for key, min_value in min_values.items():
        try:
            value = int(policy[key])
        except (TypeError, ValueError) as exc:
            raise RuntimeError(f"CONTEXT_POLICY_JSON.{key} 必须是整数") from exc
        if value < min_value:
            raise RuntimeError(f"CONTEXT_POLICY_JSON.{key} 必须 >= {min_value}")
        policy[key] = value

    raw_tool_results_dir = str(policy.get("tool_results_dir") or "").strip()
    if raw_tool_results_dir:
        tool_results_dir = Path(raw_tool_results_dir)
        if not tool_results_dir.is_absolute():
            tool_results_dir = repo_dir / tool_results_dir
    else:
        tool_results_dir = repo_dir / ".langgraph_api" / "context" / "tool-results"
    policy["tool_results_dir"] = str(tool_results_dir)

    raw_transcript_dir = str(policy.get("transcript_dir") or "").strip()
    if raw_transcript_dir:
        transcript_dir = Path(raw_transcript_dir)
        if not transcript_dir.is_absolute():
            transcript_dir = repo_dir / transcript_dir
    else:
        transcript_dir = repo_dir / ".langgraph_api" / "context" / "transcripts"
    policy["transcript_dir"] = str(transcript_dir)
    return policy


def load_settings() -> AppSettings:
    default_model = os.getenv("DEFAULT_MODEL", "mock:assistant").strip() or "mock:assistant"
    repo_dir = Path(__file__).resolve().parents[3]
    checkpoint_db_path = Path(
        os.getenv(
            "LANGGRAPH_CHECKPOINT_DB",
            str(repo_dir / ".langgraph_api" / "opendesign-checkpoints.sqlite"),
        )
    )
    memory_store_db_path = Path(
        os.getenv(
            "LANGGRAPH_MEMORY_STORE_DB",
            str(repo_dir / ".langgraph_api" / "opendesign-memory.sqlite"),
        )
    )
    admin_db_path = Path(
        os.getenv(
            "OPENDESIGN_ADMIN_DB",
            str(repo_dir / ".langgraph_api" / "opendesign-admin.sqlite"),
        )
    )
    task_system_db_path = Path(
        os.getenv(
            "OPENDESIGN_TASK_SYSTEM_DB",
            str(repo_dir / ".langgraph_api" / "opendesign-tasks.sqlite"),
        )
    )
    background_task_db_path = Path(
        os.getenv(
            "OPENDESIGN_BACKGROUND_TASK_DB",
            str(repo_dir / ".langgraph_api" / "opendesign-background-tasks.sqlite"),
        )
    )
    team_db_path = Path(
        os.getenv(
            "OPENDESIGN_TEAM_DB",
            str(repo_dir / ".langgraph_api" / "opendesign-teams.sqlite"),
        )
    )
    attachment_db_path = Path(
        os.getenv(
            "OPENDESIGN_ATTACHMENT_DB",
            str(repo_dir / ".langgraph_api" / "opendesign-attachments.sqlite"),
        )
    )
    attachment_storage_root = Path(
        os.getenv(
            "OPENDESIGN_ATTACHMENT_STORAGE_ROOT",
            str(repo_dir / ".langgraph_api" / "attachments"),
        )
    )
    dlubal_knowledge_root = Path(
        os.getenv("DLUBAL_KNOWLEDGE_ROOT", r"D:\AI\Dlubal\知识库合集")
    )
    dlubal_vectorstore_path = Path(
        os.getenv(
            "DLUBAL_VECTORSTORE_PATH",
            str(repo_dir / ".langgraph_api" / "knowledge" / "dlubal"),
        )
    )
    embedding_model = os.getenv("DLUBAL_EMBEDDING_MODEL", "text-embedding-3-large").strip()
    skills_dir = _load_backend_scoped_path("OPENDESIGN_SKILLS_DIR", _BACKEND_SKILLS_DIR)

    model_auto_fallback = _load_bool_env("MODEL_AUTO_FALLBACK", False)

    loaded_mcp_config_path = mcp_config_path()
    mcp_servers = load_mcp_servers_config(loaded_mcp_config_path)
    raw_model_policy = _load_json_env("MODEL_POLICY_JSON")
    model_policy = _normalize_model_policy(raw_model_policy, default_model)
    model_retry_policy = _load_model_retry_policy()
    context_policy = _normalize_context_policy(
        _load_json_env("CONTEXT_POLICY_JSON"),
        repo_dir,
    )

    return AppSettings(
        default_model=default_model,
        checkpoint_db_path=checkpoint_db_path,
        memory_store_db_path=memory_store_db_path,
        admin_db_path=admin_db_path,
        task_system_db_path=task_system_db_path,
        background_task_db_path=background_task_db_path,
        team_db_path=team_db_path,
        attachment_db_path=attachment_db_path,
        attachment_storage_root=attachment_storage_root,
        dlubal_knowledge_root=dlubal_knowledge_root,
        dlubal_vectorstore_path=dlubal_vectorstore_path,
        embedding_model=embedding_model,
        mcp_servers=mcp_servers,
        mcp_config_path=loaded_mcp_config_path,
        model_policy=model_policy,
        model_retry_policy=model_retry_policy,
        model_auto_fallback=model_auto_fallback,
        context_policy=context_policy,
        skills_dir=skills_dir,
    )


SETTINGS = load_settings()
