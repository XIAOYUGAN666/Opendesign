from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_DEFAULT_TOOL_PROFILES: dict[str, list[dict[str, Any]]] = {
    "design": [
        {
            "server": "local_rfem",
            "tool": "analyze_beam",
            "args": {
                "span_m": 6.0,
                "load_kn_per_m": 8.0,
                "section_width_mm": 120.0,
                "section_height_mm": 280.0,
            },
        }
    ],
    "qa": [
        {
            "server": "local_neo4j",
            "tool": "query_code",
            "args": {
                "parameter": "bending_strength_design_value",
                "conditions": {"material_grade": "TC13"},
            },
        }
    ],
}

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

_MCP_CONTROL_KEYS = {"enabled", "retries", "timeout_seconds", "backoff_seconds"}
_ENV_PLACEHOLDER = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")


@dataclass(slots=True)
class AppSettings:
    default_graph: str
    default_model: str
    mcp_servers: dict[str, dict[str, Any]]
    tool_profiles: dict[str, list[dict[str, Any]]]
    model_policy: dict[str, Any]
    model_retry_policy: dict[str, Any]
    attachment_policy: dict[str, Any]
    model_auto_fallback: bool
    structured_output_enabled: bool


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


def _expand_env_placeholders(value: Any) -> Any:
    if isinstance(value, str):
        return _ENV_PLACEHOLDER.sub(lambda match: os.getenv(match.group(1), ""), value)
    if isinstance(value, list):
        return [_expand_env_placeholders(item) for item in value]
    if isinstance(value, dict):
        return {key: _expand_env_placeholders(item) for key, item in value.items()}
    return value


def _candidate_mcp_config_paths() -> list[Path]:
    paths: list[Path] = []
    explicit_path = os.getenv("MCP_CONFIG_PATH", "").strip()
    if explicit_path:
        return [Path(explicit_path)]

    backend_dir = Path(__file__).resolve().parents[2]
    repo_dir = backend_dir.parent
    paths.extend([backend_dir / "mcp.json", repo_dir / "mcp.json"])

    deduped: list[Path] = []
    seen: set[str] = set()
    for path in paths:
        resolved = str(path if path.is_absolute() else Path.cwd() / path)
        if resolved in seen:
            continue
        seen.add(resolved)
        deduped.append(Path(resolved))
    return deduped


def _load_mcp_servers_from_file() -> dict[str, Any]:
    for path in _candidate_mcp_config_paths():
        if not path.exists():
            continue
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"{path} 不是合法 MCP JSON: {exc}") from exc
        if not isinstance(parsed, dict):
            raise RuntimeError(f"{path} 必须是 JSON 对象")

        raw_servers = parsed.get("mcpServers", parsed.get("servers", parsed))
        if not isinstance(raw_servers, dict):
            raise RuntimeError(f"{path} 的 mcpServers 必须是 JSON 对象")
        return _expand_env_placeholders(raw_servers)

    return {}


def _normalize_mcp_servers(raw_servers: dict[str, Any]) -> dict[str, dict[str, Any]]:
    normalized: dict[str, dict[str, Any]] = {}

    for server_name, raw_config in raw_servers.items():
        name = str(server_name).strip()
        if not name:
            raise RuntimeError("MCP_SERVERS_JSON 包含空 server 名称")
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


def load_settings() -> AppSettings:
    default_graph = os.getenv("DEFAULT_GRAPH_ID", "design").strip() or "design"
    default_model = os.getenv("DEFAULT_MODEL", "mock:assistant").strip() or "mock:assistant"

    attachment_policy = {
        "dynamic_clip_enabled": _load_bool_env("ATTACHMENT_DYNAMIC_CLIP_ENABLED", True),
        "scan_required": _load_bool_env("ATTACHMENT_SCAN_REQUIRED", True),
        "max_input_chars": _load_int_env("ATTACHMENT_CLIP_MAX_INPUT_CHARS", 20000, min_value=1),
        "max_file_bytes": _load_int_env("ATTACHMENT_CLIP_MAX_FILE_BYTES", 52428800, min_value=1),
    }
    model_auto_fallback = _load_bool_env("MODEL_AUTO_FALLBACK", False)
    structured_output_enabled = _load_bool_env("AGENT_STRUCTURED_OUTPUT_ENABLED", True)

    raw_mcp_servers = _load_json_env("MCP_SERVERS_JSON")
    if not raw_mcp_servers:
        raw_mcp_servers = _load_mcp_servers_from_file()
    mcp_servers = _normalize_mcp_servers(raw_mcp_servers)
    tool_profiles = _load_json_env("TOOL_PROFILES_JSON")
    raw_model_policy = _load_json_env("MODEL_POLICY_JSON")
    model_policy = _normalize_model_policy(raw_model_policy, default_model)
    model_retry_policy = _load_model_retry_policy()
    if not tool_profiles:
        tool_profiles = dict(_DEFAULT_TOOL_PROFILES)

    return AppSettings(
        default_graph=default_graph,
        default_model=default_model,
        mcp_servers=mcp_servers,
        tool_profiles=tool_profiles,
        model_policy=model_policy,
        model_retry_policy=model_retry_policy,
        attachment_policy=attachment_policy,
        model_auto_fallback=model_auto_fallback,
        structured_output_enabled=structured_output_enabled,
    )


SETTINGS = load_settings()
