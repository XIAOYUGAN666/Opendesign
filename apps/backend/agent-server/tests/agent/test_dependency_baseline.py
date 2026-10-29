from pathlib import Path

import tomllib


EXPECTED_AGENT_STACK = {
    "deepagents": "deepagents==0.7.18",
    "langchain": "langchain[mcp]==1.4.2",
    "langchain-core": "langchain-core==1.7.0",
    "langgraph": "langgraph==1.2.11",
    "langgraph-cli": "langgraph-cli[inmem]==0.4.31",
    "langgraph-sdk": "langgraph-sdk==0.4.4",
    "langchain-e2b": "langchain-e2b==0.0.6",
    "e2b": "e2b==2.46.4",
    "fastmcp": "fastmcp==4.0.3",
    "mcp": "mcp==2.2.0",
}


def test_python_version_is_pinned_to_workspace_baseline() -> None:
    assert Path(".python-version").read_text(encoding="utf-8").strip() == "3.12.10"


def test_agent_server_security_critical_stack_is_exactly_pinned() -> None:
    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    deps = set(data["project"]["dependencies"])
    joined = "\n".join(sorted(deps))

    assert set(EXPECTED_AGENT_STACK.values()) <= deps

    assert "langchain-openai==1.7.3" in deps
    assert "langsmith>=0.14.9,<1.0.0" in deps
    assert not any(dependency.startswith("langchain-deepseek") for dependency in deps)
    assert all("neo4j" not in dependency.lower() for dependency in deps)
    assert "llm-graph-builder" not in joined.lower()
    assert "dlubal" not in joined.lower()
    assert "langchain-anthropic" not in joined.lower()
    assert "openrouter" not in joined.lower()
    assert "litellm" not in joined.lower()
