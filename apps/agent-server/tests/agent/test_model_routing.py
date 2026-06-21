from unittest.mock import MagicMock

from langchain_core.messages import HumanMessage

from app.agent.model_routing import create_model_router, route_dynamic_model, score_conversation
from app.agent.models import AgentRuntimeContext


def test_short_plain_prompt_uses_flash() -> None:
    score = score_conversation([HumanMessage(content="解释这个截面")])
    assert score.total == 0
    assert route_dynamic_model(score) == "deepseek:deepseek-v4-flash"


def test_601_char_prompt_adds_one_point() -> None:
    score = score_conversation([HumanMessage(content="x" * 601)])
    assert score.total == 1


def test_code_is_sufficient_for_pro() -> None:
    score = score_conversation([HumanMessage(content="```python\nprint('x')\n```")])
    assert score.total == 2
    assert route_dynamic_model(score) == "deepseek:deepseek-v4-pro"


def test_eight_user_turns_and_complex_keyword_use_pro() -> None:
    messages = [HumanMessage(content=f"message {index}") for index in range(7)]
    messages.append(HumanMessage(content="请做完整实现"))
    score = score_conversation(messages)
    assert score.total == 2
    assert score.reasons == ("complex_keyword", "eight_user_turns")


def test_explicit_model_context_overrides_dynamic_routing() -> None:
    selected = object()
    models = {
        "openai:gpt-5.4-mini-2026-03-17": selected,
        "deepseek:deepseek-v4-flash": object(),
        "deepseek:deepseek-v4-pro": object(),
    }
    logger = MagicMock()
    request = MagicMock()
    request.messages = [HumanMessage(content="```python\nprint('x')\n```")]
    request.runtime.context = AgentRuntimeContext(modelName="openai:gpt-5.4-mini-2026-03-17")
    request.runtime.config = {}
    overridden = object()
    request.override.return_value = overridden
    handler = MagicMock(return_value="response")

    router = create_model_router(models, logger)
    result = router.wrap_model_call(request, handler)

    assert result == "response"
    request.override.assert_called_once_with(model=selected)
    handler.assert_called_once_with(overridden)
    assert request.runtime.config["metadata"]["resolved_model"] == "openai:gpt-5.4-mini-2026-03-17"
