from pathlib import Path

import tomllib


EXPECTED_AGENT_STACK = {
    "deepagents": "deepagents==0.6.12",
    "langchain": "langchain==1.4.0",
    "langchain-core": "langchain-core==1.6.2",
    "langgraph": "langgraph==1.2.11",
    "langgraph-cli": "langgraph-cli[inmem]==0.4.31",
    "langgraph-sdk": "langgraph-sdk==0.4.4",
    "langchain-e2b": "langchain-e2b==0.0.6",
    "e2b": "e2b==2.46.4",
    "langchain-mcp-adapters": "langchain-mcp-adapters==0.3.2",
    "langsmith": "langsmith==0.12.2",
}


def test_python_version_is_pinned_to_project_baseline() -> None:
    assert Path(".python-version").read_text(encoding="utf-8").strip() == "3.12.10"


def test_agent_server_security_critical_stack_is_exactly_pinned() -> None:
    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    deps = set(data["project"]["dependencies"])
    joined = "\n".join(sorted(deps))

    assert set(EXPECTED_AGENT_STACK.values()) <= deps

    assert "langchain-deepseek" in deps
    assert "langchain-openai" in deps
    assert "langchain-neo4j" in deps
    assert "fastmcp" not in joined.lower()
    assert "llm-graph-builder" not in joined.lower()
    assert "dlubal" not in joined.lower()
    assert "langchain-anthropic" not in joined.lower()
    assert "openrouter" not in joined.lower()
    assert "litellm" not in joined.lower()
