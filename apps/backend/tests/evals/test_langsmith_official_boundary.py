from __future__ import annotations

from pathlib import Path


AGENT_SERVER_ROOT = Path(__file__).resolve().parents[2]


def test_agent_server_does_not_keep_local_eval_or_observability_architecture() -> None:
    forbidden_paths = (
        AGENT_SERVER_ROOT / "src" / "evals",
        AGENT_SERVER_ROOT / "src" / "observability",
        AGENT_SERVER_ROOT / "scripts" / "langsmith",
    )

    assert all(not path.exists() for path in forbidden_paths)


def test_agent_server_keeps_langsmith_as_external_official_integration() -> None:
    env_example = (AGENT_SERVER_ROOT / "agent.env.example").read_text(encoding="utf-8")
    pyproject = (AGENT_SERVER_ROOT / "pyproject.toml").read_text(encoding="utf-8")

    assert "langsmith>=0.14.9,<1.0.0" in pyproject
    assert "LANGSMITH_TRACING=false" in env_example
    assert "LANGSMITH_API_KEY=" in env_example
    assert "LANGSMITH_PROJECT=agent-server-local" in env_example
    assert "LANGSMITH_HIDE_INPUTS=true" in env_example
    assert "LANGSMITH_HIDE_OUTPUTS=true" in env_example
    assert "LANGSMITH_HIDE_METADATA=true" in env_example
