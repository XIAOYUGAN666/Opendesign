import json
from pathlib import Path


def test_langgraph_config_registers_only_mainline_agent() -> None:
    config = json.loads(Path("langgraph.json").read_text(encoding="utf-8"))
    assert config["graphs"] == {
        "agent": "./app/agent/agent.py:make_agent",
    }
    assert all("app/title" not in graph for graph in config["graphs"].values())
    assert config["env"] == ".env"
