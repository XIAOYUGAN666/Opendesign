from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage

from app.title.graph import generate_title, normalize_title


class FakeTitleModel:
    def __init__(self) -> None:
        self.responses: list[AIMessage | Exception] = []
        self.call_count = 0

    async def ainvoke(self, messages: object) -> AIMessage:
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
async def test_generate_title_uses_model_output(fake_model: FakeTitleModel) -> None:
    fake_model.responses = [AIMessage(content='"RFEM 截面分析"')]
    assert await generate_title(fake_model, "分析 RFEM 截面") == "RFEM 截面分析"


@pytest.mark.asyncio
async def test_generate_title_retries_then_falls_back(fake_model: FakeTitleModel) -> None:
    fake_model.responses = [RuntimeError("one"), RuntimeError("two")]
    source = "  请   帮我分析这个结构模型并给出详细建议  " + "长" * 40
    assert await generate_title(fake_model, source) == "请 帮我分析这个结构模型并给出详细建议 " + "长" * 20
    assert fake_model.call_count == 2
