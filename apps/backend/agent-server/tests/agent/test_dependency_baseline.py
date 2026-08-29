from pathlib import Path

import tomllib


def test_python_version_is_pinned_to_project_baseline() -> None:
    assert Path(".python-version").read_text(encoding="utf-8").strip() == "3.12.10"


def test_agent_server_dependencies_are_official_agent_stack_only() -> None:
    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    deps = set(data["project"]["dependencies"])
    joined = "\n".join(sorted(deps))

    for required in (
        "deepagents==0.6.10",
        "langchain>=1.0,<2.0",
        "langchain-core>=1.0,<2.0",
        "langgraph-cli[inmem]==0.4.30",
        "langgraph-sdk==0.4.2",
        "langchain-mcp-adapters>=0.3,<0.4",
        "langsmith>=0.3.0",
        "langchain-deepseek",
        "langchain-openai",
    ):
        assert required in deps

    assert "langchain-neo4j" in deps
    assert "fastmcp" not in joined.lower()
    assert "llm-graph-builder" not in joined.lower()
    assert "dlubal" not in joined.lower()
    assert "langchain-anthropic" not in joined.lower()
    assert "openrouter" not in joined.lower()
    assert "litellm" not in joined.lower()
