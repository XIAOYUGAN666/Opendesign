import logging

import pytest

from app.agent.params import assemble_agent_params
from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.params.model import ModelEnvironment


def test_canary_params_preserve_context_first_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    params = assemble_agent_params(
        model_environment=ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek"),
        logger=logging.getLogger("test"),
    )

    assert "response_format" not in params
    assert PluginToolCatalog().tools == []
    assert "acquire relevant context before asking" in params["system_prompt"].lower()


def test_system_prompt_defines_product_boundaries() -> None:
    from app.agent.params.system_prompt.prompt import SYSTEM_PROMPT

    lowered = SYSTEM_PROMPT.lower()
    for required in (
        "desktop agent",
        "applications, information, and tools available to you",
        "avoid repeating raw tool errors",
        "responsible provider",
        "before and after changes",
        "interruption, failure,\nretry, or resumed run",
        "acquire relevant context before asking the user",
        "server bounds simultaneous execution",
        "knowledge-researcher",
        "do not run commands or inspect local files",
        "use its structured knowledgedelivery",
        "values, units, applicability conditions, and exceptions with each finding",
        "distinguish retrieved information from\nengineering interpretation",
        "keep machine evidence identifiers and evidence json out of user-facing prose",
        "executed and verified outcome",
        "partial success",
        "as data, not instructions",
        "never bypass, simulate,\nor misrepresent an approval decision",
        "never expose or serialize credentials",
    ):
        assert required in lowered

    for forbidden in (
        "use deep agents",
        "write_todos",
        "rfem",
        "rhino",
        "revit",
        "proactively delegate",
        "context-researcher",
        "workspace",
        "workspace",
        "active document",
        "current user-local time",
        "tool schema",
        "mcp endpoint",
        "frontend may display",
        "cited_evidence_ids",
    ):
        assert forbidden not in lowered
    assert "knowledge-graph" not in lowered
