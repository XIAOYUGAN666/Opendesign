from types import SimpleNamespace
import pytest

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.agent.params.middleware.context_tokens import estimate_input_tokens, compaction_trigger
from app.agent.params.model.catalog import MODEL_CAPACITIES, resolve_input_limit


def test_configured_model_limits_and_output_reserve():
    assert {key: (value.context_window, value.max_output) for key, value in MODEL_CAPACITIES.items()} == {
        "deepseek:deepseek-flash": (1048576, 393216),
        "deepseek:deepseek-v4-pro": (1048576, 393216),
        "openai:gpt-6-luna": (1050000, 128000),
        "openai:gpt-6.1-terra": (1050000, 128000),
    }
    assert resolve_input_limit("deepseek:deepseek-flash", 2048) == 1046528
    assert resolve_input_limit("openai:gpt-6-luna", None) == 922000
    assert resolve_input_limit("custom:model", None) is None


def test_budget_counts_sent_content_without_tool_artifacts():
    request = SimpleNamespace(
        model=SimpleNamespace(get_num_tokens=len),
        system_message=SystemMessage(content="system"),
        messages=[
            HumanMessage(content="question"),
            AIMessage(content="answer", tool_calls=[{"id": "c", "name": "query", "args": {"q": "SEARCH"}}]),
            ToolMessage(content="RESULT", artifact={"private": "NOT_SENT" * 10000}, tool_call_id="c"),
        ],
        tools=[{"type": "function", "function": {"name": "query", "parameters": {"type": "object"}}}],
        response_format=None,
    )
    estimate = estimate_input_tokens(request)
    assert len("systemquestionanswerSEARCHRESULT") < estimate < 500
    request.messages[2] = request.messages[2].model_copy(update={"artifact": None})
    assert estimate_input_tokens(request) == estimate


@pytest.mark.parametrize(("limit", "expected"), [(10000, 8500), (10001, 8501), (None, None)])
def test_actual_model_compacts_at_eighty_five_percent(limit, expected):
    assert compaction_trigger(limit) == expected
