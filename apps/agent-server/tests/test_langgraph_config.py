import json
from pathlib import Path


def test_langgraph_config_registers_mainline_agent_and_title() -> None:
    config = json.loads(Path("langgraph.json").read_text(encoding="utf-8"))
    assert config["graphs"] == {
        "agent": "./app/agent/mainline/agent.py:make_agent",
        "title": "./app/title/graph.py:make_title_graph",
    }
    assert config["env"] == ".env"
