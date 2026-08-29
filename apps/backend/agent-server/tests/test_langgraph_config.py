import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_workbench_graph_uses_the_stable_agent_id() -> None:
    config = json.loads(
        (PROJECT_ROOT / "langgraph.json").read_text(encoding="utf-8")
    )

    assert config["graphs"] == {"agent": "./app/agent/agent.py:agent"}


def test_langgraph_config_registers_only_mainline_agent() -> None:
    config = json.loads(Path("langgraph.json").read_text(encoding="utf-8"))
    assert config["graphs"] == {
        "agent": "./app/agent/agent.py:agent",
    }
    assert all("app/title" not in graph for graph in config["graphs"].values())
    assert config["env"] == ".env"
