from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

import app.title.graph as title_graph
from app.title.graph import generate_title, normalize_title


class FakeTitleModel:
    def __init__(self) -> None:
        self.responses: list[AIMessage | Exception] = []
        self.calls: list[list[BaseMessage]] = []
        self.call_count = 0

    async def ainvoke(self, messages: list[BaseMessage]) -> AIMessage:
        self.calls.append(messages)
        self.call_count += 1
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


@pytest.fixture
def fake_model() -> FakeTitleModel:
    return FakeTitleModel()


def test_normalize_title_removes_quotes_whitespace_and_caps_unicode() -> None:
    raw = '  "结构   分析 ' + "测" * 80 + '"  '
    title = normalize_title(raw)
    assert not title.startswith('"')
    assert "  " not in title
    assert len(title) == 60


@pytest.mark.asyncio
async def test_generate_title_uses_first_question_and_answer(
    fake_model: FakeTitleModel,
) -> None:
    fake_model.responses = [AIMessage(content='"RFEM 截面分析"')]
    assert (
        await generate_title(
            fake_model,
            "分析 RFEM 截面",
            "该截面的应力集中在翼缘连接处。",
        )
        == "RFEM 截面分析"
    )

    request = fake_model.calls[0]
    assert "用户首条问题：分析 RFEM 截面" in str(request[1].content)
    assert "助手首条回答：该截面的应力集中在翼缘连接处。" in str(request[1].content)


def test_extract_first_turn_ignores_messages_outside_first_pair() -> None:
    messages = [
        AIMessage(content="系统前置消息"),
        HumanMessage(content="第一问"),
        HumanMessage(content="第一问补充"),
        AIMessage(content="第一答"),
        HumanMessage(content="第二问"),
        AIMessage(content="第二答"),
    ]

    assert title_graph.extract_first_turn(messages) == ("第一问", "第一答")


def test_extract_first_turn_accepts_serialized_message_dicts() -> None:
    messages = [
        {"type": "ai", "content": "系统前置消息"},
        {"type": "human", "content": "第一问"},
        {"type": "human", "content": "第一问补充"},
        {"type": "ai", "content": "第一答"},
    ]

    assert title_graph.extract_first_turn(messages) == ("第一问", "第一答")


@pytest.mark.asyncio
async def test_generate_title_retries_then_falls_back(fake_model: FakeTitleModel) -> None:
    fake_model.responses = [RuntimeError("one"), RuntimeError("two")]
    source = "  请   帮我分析这个结构模型并给出详细建议  " + "长" * 40
    assert (
        await generate_title(fake_model, source, "结构整体稳定，但局部需要加固。")
        == "请 帮我分析这个结构模型并给出详细建议 " + "长" * 20
    )
    assert fake_model.call_count == 2


@pytest.mark.asyncio
async def test_generate_title_without_answer_uses_question_fallback(
    fake_model: FakeTitleModel,
) -> None:
    source = "  请   分析这个结构  "

    assert await generate_title(fake_model, source, "") == "请 分析这个结构"
    assert fake_model.call_count == 0


@pytest.mark.asyncio
async def test_make_title_graph_uses_local_deepseek_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class FakeChatDeepSeek:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek")
    monkeypatch.setattr(title_graph, "ChatDeepSeek", FakeChatDeepSeek)

    await title_graph.make_title_graph()

    assert captured == {
        "model": title_graph.TITLE_MODEL_ID,
        "api_key": "deepseek",
        "temperature": title_graph.TITLE_MODEL_TEMPERATURE,
        "timeout": title_graph.TITLE_MODEL_TIMEOUT,
        "max_retries": title_graph.TITLE_MODEL_MAX_RETRIES,
    }


@pytest.mark.asyncio
async def test_make_title_graph_requires_local_deepseek_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    with pytest.raises(
        title_graph.TitleModelConfigError,
        match="title graph requires DEEPSEEK_API_KEY",
    ):
        await title_graph.make_title_graph()


def test_title_graph_does_not_import_agent_model_package() -> None:
    source = title_graph.__loader__.get_source(title_graph.__name__)
    assert source is not None
    assert "app.agent.params.model" not in source
