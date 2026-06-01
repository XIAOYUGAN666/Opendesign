from __future__ import annotations

import asyncio
import json

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool

from app.agent.graph import _build_graph
from app.agent.rag.dlubal import (
    build_dlubal_query,
    grade_dlubal_results,
    grade_dlubal_tool_payload,
    is_dlubal_intent,
    route_after_dlubal_grade,
    route_dlubal_entry,
)


def _fake_dlubal_tool(payloads: list[str]):
    calls: list[dict[str, object]] = []

    def search_dlubal_knowledge(query: str, k: int = 5) -> str:
        calls.append({"query": query, "k": k})
        return payloads.pop(0)

    return (
        StructuredTool.from_function(
            func=search_dlubal_knowledge,
            name="search_dlubal_knowledge",
            description="Search Dlubal knowledge",
        ),
        calls,
    )


def _ready_payload(query: str = "RFEM 6 荷载组合") -> str:
    return json.dumps(
        {
            "status": "ready",
            "query": query,
            "hits": [
                {
                    "content": "RFEM 6 可通过荷载向导和组合向导生成荷载组合。",
                    "citation": "RFEM6用户手册.pdf p.42",
                }
            ],
            "error": None,
        }
    )


def _no_hits_payload(query: str = "RFEM 6 荷载组合") -> str:
    return json.dumps({"status": "no_hits", "query": query, "hits": [], "error": None})


def _irrelevant_ready_payload(query: str = "RFEM 6 荷载组合") -> str:
    return json.dumps({"status": "ready", "query": query, "hits": [], "error": None})


def test_graph_forces_dlubal_tool_for_enabled_domain_question(monkeypatch):
    async def fake_ainvoke_with_retry(model, messages, settings):
        return AIMessage(content="可以按手册证据设置荷载组合。[1]")

    monkeypatch.setattr(
        "app.agent.rag.dlubal.ainvoke_with_retry",
        fake_ainvoke_with_retry,
    )
    tool, calls = _fake_dlubal_tool([_ready_payload()])
    graph = _build_graph([tool])

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="RFEM 6 里怎么设置荷载组合？")],
                "dlubal_knowledge_enabled": True,
            }
        )
    )

    assert calls == [{"query": "RFEM 6 里怎么设置荷载组合？", "k": 5}]
    assert result["dlubal_rag_status"] == "relevant"
    assert result["last_knowledge_results"][0]["citation"] == "RFEM6用户手册.pdf p.42"
    assert result["messages"][-1].content.strip()


def test_graph_event_stream_includes_dlubal_tool_for_enabled_domain_question(
    monkeypatch,
):
    async def fake_ainvoke_with_retry(model, messages, settings):
        return AIMessage(content="事件流路径使用了 Dlubal 检索证据。[1]")

    monkeypatch.setattr(
        "app.agent.rag.dlubal.ainvoke_with_retry",
        fake_ainvoke_with_retry,
    )
    tool, calls = _fake_dlubal_tool([_ready_payload()])
    graph = _build_graph([tool])

    async def collect_events():
        events = []
        async for event in graph.astream_events(
            {
                "messages": [HumanMessage(content="Dlubal RFEM 6 荷载组合怎么设置？")],
                "dlubal_knowledge_enabled": True,
            },
            version="v2",
        ):
            events.append(event)
        return events

    events = asyncio.run(collect_events())
    tool_events = [
        event
        for event in events
        if event.get("event") in {"on_tool_start", "on_tool_end"}
        and event.get("name") == "search_dlubal_knowledge"
    ]
    tool_start = next(
        event for event in tool_events if event.get("event") == "on_tool_start"
    )
    tool_end = next(
        event for event in tool_events if event.get("event") == "on_tool_end"
    )
    tool_output = tool_end.get("data", {}).get("output")
    tool_payload = json.loads(getattr(tool_output, "content", str(tool_output)))

    assert calls == [{"query": "Dlubal RFEM 6 荷载组合怎么设置？", "k": 5}]
    assert tool_start.get("data", {}).get("input") == {
        "query": "Dlubal RFEM 6 荷载组合怎么设置？",
        "k": 5,
    }
    assert tool_payload["status"] == "ready"
    assert tool_payload["hits"][0]["citation"] == "RFEM6用户手册.pdf p.42"


def test_graph_rewrites_once_after_no_hits_results(monkeypatch):
    async def fake_ainvoke_with_retry(model, messages, settings):
        return AIMessage(content="重写检索后找到了相关 RFEM 证据。[1]")

    monkeypatch.setattr(
        "app.agent.rag.dlubal.ainvoke_with_retry",
        fake_ainvoke_with_retry,
    )
    tool, calls = _fake_dlubal_tool([_no_hits_payload(), _ready_payload()])
    graph = _build_graph([tool])

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="RFEM 6 里怎么设置荷载组合？")],
                "dlubal_knowledge_enabled": True,
            }
        )
    )

    assert len(calls) == 2
    assert calls[1]["query"].endswith("官方文档 结构分析")
    assert result["dlubal_rag_status"] == "relevant"


def test_graph_rewrites_once_after_irrelevant_ready_results(monkeypatch):
    async def fake_ainvoke_with_retry(model, messages, settings):
        return AIMessage(content="空 ready 结果重写后找到了相关 RSTAB 证据。[1]")

    monkeypatch.setattr(
        "app.agent.rag.dlubal.ainvoke_with_retry",
        fake_ainvoke_with_retry,
    )
    tool, calls = _fake_dlubal_tool([_irrelevant_ready_payload(), _ready_payload()])
    graph = _build_graph([tool])

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="RSTAB 9 钢结构稳定分析怎么做？")],
                "dlubal_knowledge_enabled": True,
            }
        )
    )

    assert len(calls) == 2
    assert calls[1]["query"].endswith("官方文档 结构分析")
    assert result["dlubal_rag_status"] == "relevant"


def test_graph_stops_after_retry_limit_with_no_answer(monkeypatch):
    async def fake_ainvoke_with_retry(model, messages, settings):
        raise AssertionError("no-answer path must not invoke the answer model")

    monkeypatch.setattr(
        "app.agent.rag.dlubal.ainvoke_with_retry",
        fake_ainvoke_with_retry,
    )
    tool, calls = _fake_dlubal_tool([_no_hits_payload(), _no_hits_payload()])
    graph = _build_graph([tool])

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="RFEM 6 里怎么设置荷载组合？")],
                "dlubal_knowledge_enabled": True,
            }
        )
    )

    assert len(calls) == 2
    assert "不会编造" in result["messages"][-1].content


def test_graph_keeps_dlubal_tool_out_of_normal_agent_path(monkeypatch):
    captured_tool_names: list[list[str]] = []

    class FakeRunnable:
        async def ainvoke(self, messages):
            return AIMessage(content="normal agent response")

    def fake_bind_tools(model, tools):
        captured_tool_names.append([tool.name for tool in tools])
        return FakeRunnable()

    monkeypatch.setattr("app.agent.nodes.bind_tools", fake_bind_tools)
    tool, calls = _fake_dlubal_tool([_ready_payload()])
    graph = _build_graph([tool])

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="React 里怎么写一个 greeting component？")],
                "dlubal_knowledge_enabled": True,
            }
        )
    )

    assert result["messages"][-1].content == "normal agent response"
    assert calls == []
    assert captured_tool_names
    assert all(
        "search_dlubal_knowledge" not in tool_names
        for tool_names in captured_tool_names
    )


def test_dlubal_intent_requires_enabled_state():
    state = {
        "messages": [HumanMessage(content="RFEM 6 里怎么设置荷载组合？")],
        "dlubal_knowledge_enabled": False,
    }

    assert route_dlubal_entry(state) == "agent"


def test_dlubal_intent_routes_enabled_domain_question_to_rag():
    messages = [HumanMessage(content="RSTAB 9 钢结构稳定分析怎么做？")]
    state = {"messages": messages, "dlubal_knowledge_enabled": True}

    assert is_dlubal_intent(messages) is True
    assert route_dlubal_entry(state) == "dlubal_generate_query"


def test_non_dlubal_question_uses_normal_agent_even_when_enabled():
    messages = [HumanMessage(content="React 里怎么写一个 greeting component？")]
    state = {"messages": messages, "dlubal_knowledge_enabled": True}

    assert is_dlubal_intent(messages) is False
    assert route_dlubal_entry(state) == "agent"


def test_product_workflow_questions_route_to_dlubal_rag():
    for question in [
        "RFEM 6 怎么设置材料?",
        "RFEM 里怎么划分网格?",
        "RSTAB 截面库在哪?",
    ]:
        messages = [HumanMessage(content=question)]
        state = {"messages": messages, "dlubal_knowledge_enabled": True}

        assert is_dlubal_intent(messages) is True
        assert route_dlubal_entry(state) == "dlubal_generate_query"


def test_product_questions_without_structural_terms_route_to_dlubal_rag():
    for question in [
        "RFEM 6 怎么设置单位？",
        "RSTAB 9 许可证怎么激活？",
    ]:
        messages = [HumanMessage(content=question)]
        state = {"messages": messages, "dlubal_knowledge_enabled": True}

        assert is_dlubal_intent(messages) is True
        assert route_dlubal_entry(state) == "dlubal_generate_query"


def test_generic_structural_question_without_product_uses_normal_agent():
    messages = [HumanMessage(content="帮我解释有限元思想")]
    state = {"messages": messages, "dlubal_knowledge_enabled": True}

    assert is_dlubal_intent(messages) is False
    assert route_dlubal_entry(state) == "agent"


def test_build_dlubal_query_uses_latest_question():
    state = {
        "messages": [
            HumanMessage(content="RFEM 里材料怎么设置？"),
            HumanMessage(content="RSTAB 9 结果组合怎么查看？  "),
        ]
    }

    assert build_dlubal_query(state) == "RSTAB 9 结果组合怎么查看？"


def test_grade_payload_classifies_ready_and_no_hits():
    ready_payload = {
        "status": "ready",
        "query": "RFEM 6 荷载组合",
        "hits": [
            {
                "content": "荷载组合用于组合荷载工况。",
                "citation": "RFEM6用户手册.pdf p.12",
            }
        ],
        "error": None,
    }
    no_hits_payload = {
        "status": "no_hits",
        "query": "RFEM 6 荷载组合",
        "hits": [],
        "error": None,
    }

    ready = grade_dlubal_tool_payload(
        ToolMessage(content=json.dumps(ready_payload), tool_call_id="call-1")
    )
    no_hits = grade_dlubal_tool_payload(
        ToolMessage(content=json.dumps(no_hits_payload), tool_call_id="call-2")
    )

    assert ready["dlubal_rag_status"] == "relevant"
    assert ready["dlubal_rag_results"] == ready_payload["hits"]
    assert no_hits["dlubal_rag_status"] == "no_hits"
    assert no_hits["dlubal_rag_results"] == []


def test_grade_payload_classifies_ready_high_distance_hits_as_irrelevant():
    payload = {
        "status": "ready",
        "query": "RFEM 6 单位",
        "hits": [
            {
                "content": "这段内容有引用但距离太远，不能作为可靠依据。",
                "citation": "RFEM6用户手册.pdf p.12",
                "score": 9.0,
            }
        ],
        "error": None,
    }

    graded = grade_dlubal_tool_payload(
        ToolMessage(content=json.dumps(payload), tool_call_id="call-1")
    )

    assert graded["dlubal_rag_status"] == "irrelevant"
    assert graded["dlubal_rag_results"] == []


def test_grade_results_uses_matching_dlubal_tool_call_id():
    dlubal_payload = {
        "status": "ready",
        "query": "RFEM 6 材料",
        "hits": [
            {
                "content": "可以在材料库中选择或定义材料。",
                "citation": "RFEM6用户手册.pdf p.22",
            }
        ],
        "error": None,
    }
    unrelated_payload = {
        "status": "error",
        "query": "unrelated",
        "hits": [],
        "error": "wrong tool",
    }
    state = {
        "messages": [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_dlubal_knowledge",
                        "args": {"query": "RFEM 6 材料", "k": 5},
                        "id": "dlubal-call",
                    }
                ],
            ),
            ToolMessage(
                content=json.dumps(dlubal_payload),
                tool_call_id="dlubal-call",
                name="search_dlubal_knowledge",
            ),
            ToolMessage(
                content=json.dumps(unrelated_payload),
                tool_call_id="other-call",
            ),
        ],
        "dlubal_rag_query": "RFEM 6 材料",
    }

    graded = grade_dlubal_results(state)

    assert graded["dlubal_rag_status"] == "relevant"
    assert graded["dlubal_rag_results"] == dlubal_payload["hits"]


def test_grade_results_does_not_reuse_stale_dlubal_tool_result():
    old_payload = {
        "status": "ready",
        "query": "RFEM 6 材料",
        "hits": [
            {
                "content": "可以在材料库中选择或定义材料。",
                "citation": "RFEM6用户手册.pdf p.22",
            }
        ],
        "error": None,
    }
    state = {
        "messages": [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_dlubal_knowledge",
                        "args": {"query": "RFEM 6 材料", "k": 5},
                        "id": "old-call",
                    }
                ],
            ),
            ToolMessage(
                content=json.dumps(old_payload),
                tool_call_id="old-call",
                name="search_dlubal_knowledge",
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_dlubal_knowledge",
                        "args": {"query": "RSTAB 截面库", "k": 5},
                        "id": "new-call",
                    }
                ],
            ),
        ],
        "dlubal_rag_query": "RSTAB 截面库",
    }

    graded = grade_dlubal_results(state)

    assert graded["dlubal_rag_status"] == "error"
    assert "Dlubal" in graded["dlubal_rag_error"]
    assert "工具结果" in graded["dlubal_rag_error"]
    assert graded["last_knowledge_results"] == []


def test_route_after_grade_retries_once_then_stops():
    assert (
        route_after_dlubal_grade(
            {"dlubal_rag_status": "irrelevant", "dlubal_rag_attempts": 1}
        )
        == "dlubal_rewrite_query"
    )
    assert (
        route_after_dlubal_grade(
            {"dlubal_rag_status": "irrelevant", "dlubal_rag_attempts": 2}
        )
        == "dlubal_no_answer"
    )


def test_route_after_grade_retries_no_hits_once_then_stops():
    assert (
        route_after_dlubal_grade(
            {"dlubal_rag_status": "no_hits", "dlubal_rag_attempts": 1}
        )
        == "dlubal_rewrite_query"
    )
    assert (
        route_after_dlubal_grade(
            {"dlubal_rag_status": "no_hits", "dlubal_rag_attempts": 2}
        )
        == "dlubal_no_answer"
    )
