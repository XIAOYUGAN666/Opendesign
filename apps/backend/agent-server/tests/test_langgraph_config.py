import json
from pathlib import Path


WORKSPACE_ROOT = Path(__file__).resolve().parents[1]


def test_agent_graph_uses_the_stable_agent_id() -> None:
    config = json.loads(
        (WORKSPACE_ROOT / "langgraph.json").read_text(encoding="utf-8")
    )

    assert config["graphs"]["agent"] == "./app/agent/agent.py:agent"


def test_langgraph_config_registers_main_and_delegated_graphs() -> None:
    config = json.loads(Path("langgraph.json").read_text(encoding="utf-8"))
    assert config["graphs"] == {
        "agent": "./app/agent/agent.py:agent",
        "plugin_subagent": "./app/agent/plugin_runtime/subagents/graph.py:plugin_subagent",
        "knowledge_subagent": "./app/agent/params/subagents/knowledge_researcher/deployment.py:knowledge_subagent",
    }
    assert all("app/title" not in graph for graph in config["graphs"].values())
    assert config["env"] == ".env"
    assert config["auth"] == {
        "path": "./app/security/auth.py:auth",
        "disable_studio_auth": True,
    }
    assert set(config["http"]) == {
        "app",
        "middleware_order",
        "enable_custom_route_auth",
        "cors",
    }
    assert config["http"]["app"] == "./app/control_api/app.py:app"
    assert config["http"]["middleware_order"] == "auth_first"
    assert config["http"]["enable_custom_route_auth"] is True


def test_browser_development_cors_allows_only_the_local_next_origin() -> None:
    config = json.loads(
        (WORKSPACE_ROOT / "langgraph.json").read_text(encoding="utf-8")
    )

    assert config["http"]["cors"] == {
        "allow_origins": ["http://localhost:3000"],
        "allow_methods": ["*"],
        "allow_headers": ["*"],
        "allow_credentials": False,
        "expose_headers": [
            "x-pagination-total",
            "x-pagination-next",
            "content-location",
            "content-disposition",
        ],
    }
    assert "https://example.com" not in config["http"]["cors"]["allow_origins"]
    assert "null" not in config["http"]["cors"]["allow_origins"]
