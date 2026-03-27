from __future__ import annotations

import json
import os
from dataclasses import dataclass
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


@dataclass(slots=True)
class AppSettings:
    default_graph: str
    default_model: str
    mcp_servers: dict[str, dict[str, Any]]
    tool_profiles: dict[str, list[dict[str, Any]]]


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


def load_settings() -> AppSettings:
    default_graph = os.getenv("DEFAULT_GRAPH_ID", "design").strip() or "design"
    default_model = os.getenv("DEFAULT_MODEL", "mock:assistant").strip() or "mock:assistant"
    mcp_servers = _load_json_env("MCP_SERVERS_JSON")
    tool_profiles = _load_json_env("TOOL_PROFILES_JSON")
    if not tool_profiles:
        tool_profiles = dict(_DEFAULT_TOOL_PROFILES)

    return AppSettings(
        default_graph=default_graph,
        default_model=default_model,
        mcp_servers=mcp_servers,
        tool_profiles=tool_profiles,
    )


SETTINGS = load_settings()
