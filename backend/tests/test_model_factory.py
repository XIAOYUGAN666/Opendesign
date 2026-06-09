from __future__ import annotations

from types import SimpleNamespace

from app.agent.runtime.modeling import candidate_model_route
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


def test_candidate_model_route_uses_manual_selection_without_complex_upgrade(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-test")
    settings = SimpleNamespace(
        model_policy={
            "default_model": "openai:gpt-5.4-mini",
            "complex_model": "openai:gpt-5.5",
            "fallback_models": ["deepseek:deepseek-v4-flash"],
            "complexity": {"input_chars_threshold": 10},
        },
        model_auto_fallback=True,
    )

    route = candidate_model_route(
        messages=[_FakeMessage("x" * 100)],
        settings=settings,
        model_selection={"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"},
    )

    assert route.selection == {"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"}
    assert [candidate.model_id for candidate in route.candidates] == [
        "deepseek:deepseek-v4-pro",
        "deepseek:deepseek-v4-flash",
    ]
    assert route.candidates[0].reason == "manual"


def test_candidate_model_route_falls_back_to_auto_when_manual_model_is_unavailable(
    monkeypatch,
):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    settings = SimpleNamespace(
        model_policy={
            "default_model": "openai:gpt-5.4-mini",
            "complex_model": "openai:gpt-5.5",
            "fallback_models": [],
            "complexity": {"input_chars_threshold": 999},
        },
        model_auto_fallback=False,
    )

    route = candidate_model_route(
        messages=[_FakeMessage("short")],
        settings=settings,
        model_selection={"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"},
    )

    assert route.selection == {"mode": "auto"}
    assert route.candidates[0].model_id == "openai:gpt-5.4-mini"
    assert route.candidates[0].reason == "auto-default"


def test_candidate_model_route_keeps_auto_complex_selection():
    settings = SimpleNamespace(
        model_policy={
            "default_model": "openai:gpt-5.4-mini",
            "complex_model": "openai:gpt-5.5",
            "fallback_models": [],
            "complexity": {"input_chars_threshold": 10},
        },
        model_auto_fallback=False,
    )

    route = candidate_model_route(
        messages=[_FakeMessage("x" * 100)],
        settings=settings,
        model_selection={"mode": "auto"},
    )

    assert route.selection == {"mode": "auto"}
    assert route.candidates[0].model_id == "openai:gpt-5.5"
    assert route.candidates[0].reason == "auto-complex"


def test_candidate_model_route_defaults_missing_auto_fallback_to_disabled():
    settings = SimpleNamespace(
        model_policy={
            "default_model": "openai:gpt-5.4-mini",
            "complex_model": "openai:gpt-5.5",
            "fallback_models": ["deepseek:deepseek-v4-flash"],
            "complexity": {"input_chars_threshold": 999},
        },
    )

    route = candidate_model_route(
        messages=[_FakeMessage("short")],
        settings=settings,
        model_selection={"mode": "auto"},
    )

    assert route.selection == {"mode": "auto"}
    assert [candidate.model_id for candidate in route.candidates] == [
        "openai:gpt-5.4-mini"
    ]
    assert route.candidates[0].reason == "auto-default"
