from __future__ import annotations

from app.runtime import model_factory
from app.runtime.model_factory import (
    build_chat_model,
    build_model_middleware,
    select_model_for_messages,
    select_relevant_tools_for_messages,
    should_expose_web_search_tools,
)


class _FakeMessage:
    def __init__(self, content: str) -> None:
        self.content = content
        self.type = "human"


def test_build_chat_model_uses_provider_model_and_params(monkeypatch):
    calls = []

    def fake_init_chat_model(model_name, **kwargs):
        calls.append((model_name, kwargs))
        return object()

    monkeypatch.setattr(model_factory, "init_chat_model", fake_init_chat_model)

    model = build_chat_model(
        "deepseek:deepseek-chat",
        {
            "model_params": {
                "default": {"temperature": 0},
                "deepseek": {"timeout": 20},
                "deepseek:deepseek-chat": {"max_tokens": 2048},
            }
        },
    )

    assert model is not None
    assert calls == [
        (
            "deepseek-chat",
            {
                "model_provider": "deepseek",
                "temperature": 0,
                "timeout": 20,
                "max_tokens": 2048,
            },
        )
    ]


def test_select_model_for_messages_uses_complex_model_for_long_input():
    selected = select_model_for_messages(
        messages=[_FakeMessage("x" * 200)],
        model_policy={
            "default_model": "deepseek:deepseek-chat",
            "complex_model": "openai:gpt-5-nano",
            "complexity": {"input_chars_threshold": 120},
        },
    )

    assert selected == "openai:gpt-5-nano"


def test_tool_selection_keeps_tools_hidden_for_general_questions():
    assert not should_expose_web_search_tools("你是什么模型？")
    assert not should_expose_web_search_tools("解释一下这个方案的优缺点")

    tools = [{"name": "tavily_search", "description": "Search the web"}]
    selected = select_relevant_tools_for_messages(
        messages=[_FakeMessage("用户最新问题：\n你是什么模型？")],
        tools=tools,
    )

    assert selected == []


def test_tool_selection_exposes_search_tool_for_current_or_source_requests():
    tools = [
        {"name": "tavily_search", "description": "Search the web for current information"},
        {"name": "local_calculator", "description": "Do math"},
    ]

    selected = select_relevant_tools_for_messages(
        messages=[_FakeMessage("用户最新问题：\n请联网搜索 DeepSeek 最新文档并给出来源")],
        tools=tools,
    )

    assert selected == [tools[0]]


def test_tool_selection_exposes_search_tool_for_current_weather_requests():
    tools = [
        {"name": "tavily_search", "description": "Search the web for current information"},
        {"name": "local_calculator", "description": "Do math"},
    ]

    selected = select_relevant_tools_for_messages(
        messages=[_FakeMessage("现在南京是什么天气")],
        tools=tools,
    )

    assert selected == [tools[0]]


def test_model_middleware_starts_with_tool_selection_middleware():
    middleware = build_model_middleware(
        model_policy={"default_model": "deepseek:deepseek-chat"},
        retry_policy={"max_retries": 0},
        fallback_enabled=False,
    )

    assert middleware[0].__class__.__name__ == "ToolSelectionMiddleware"
