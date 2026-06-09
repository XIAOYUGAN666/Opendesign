from __future__ import annotations

import json

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool

from app.agent.rag.knowledge import (
    DLUBAL_SOURCE_ID,
    grade_knowledge_results,
    request_knowledge_retrieval,
    rewrite_knowledge_query,
    route_after_knowledge_grade,
    route_after_knowledge_selection,
    select_knowledge_sources,
)
from app.agent.state import AgentState
from app.knowledge.runtime import KnowledgeSourceDescriptor, KnowledgeSourceRegistry


def _tool(name: str):
    return StructuredTool.from_function(
        func=lambda query, k=5: query,
        name=name,
        description=f"Search {name}",
    )


def _source(
    source_id: str,
    *,
    tool_name: str,
    terms: tuple[str, ...],
    requires_flag: str | None = None,
    rewrite_suffix: str = "",
) -> KnowledgeSourceDescriptor:
    return KnowledgeSourceDescriptor(
        id=source_id,
        name=source_id,
        description=f"{source_id} knowledge",
        tool=_tool(tool_name),
        domain_terms=terms,
        requires_flag=requires_flag,
        rewrite_suffix=rewrite_suffix,
    )


def _payload(query: str, content: str, citation: str) -> str:
    return json.dumps(
        {
            "status": "ready",
            "query": query,
            "hits": [{"content": content, "citation": citation}],
            "error": None,
        },
        ensure_ascii=False,
    )


def _assert_no_legacy_dlubal_state(update: dict) -> None:
    assert not any(key.startswith("dlubal_rag_") for key in update)


def test_agent_state_has_no_legacy_dlubal_rag_fields():
    assert not any(key.startswith("dlubal_rag_") for key in AgentState.__annotations__)


def test_knowledge_registry_selects_multiple_enabled_sources_by_domain_terms():
    registry = KnowledgeSourceRegistry(
        [
            _source(
                DLUBAL_SOURCE_ID,
                tool_name="search_dlubal_knowledge",
                terms=("dlubal", "rfem", "rstab"),
                requires_flag="dlubal_knowledge_enabled",
            ),
            _source(
                "company_wood",
                tool_name="search_company_wood_knowledge",
                terms=("木结构", "wood", "凉亭"),
                requires_flag="company_knowledge_enabled",
            ),
        ]
    )

    selected = registry.select_for_messages(
        messages=[HumanMessage(content="在 RFEM 中建造一个木结构凉亭")],
        state={"dlubal_knowledge_enabled": True, "company_knowledge_enabled": True},
    )

    assert [source.id for source in selected] == [DLUBAL_SOURCE_ID, "company_wood"]


def test_select_knowledge_sources_populates_generic_state_only():
    registry = KnowledgeSourceRegistry(
        [
            _source(
                DLUBAL_SOURCE_ID,
                tool_name="search_dlubal_knowledge",
                terms=("rfem",),
                requires_flag="dlubal_knowledge_enabled",
            )
        ]
    )

    update = select_knowledge_sources(
        {
            "messages": [HumanMessage(content="RFEM 6 里怎么设置材料？")],
            "dlubal_knowledge_enabled": True,
        },
        registry,
    )

    assert update["knowledge_selected_source_ids"] == [DLUBAL_SOURCE_ID]
    assert update["knowledge_query"] == "RFEM 6 里怎么设置材料？"
    assert update["knowledge_attempts"] == 0
    _assert_no_legacy_dlubal_state(update)
    assert route_after_knowledge_selection(update) == "knowledge_request_tool"


def test_request_knowledge_retrieval_emits_tool_calls_for_selected_sources():
    registry = KnowledgeSourceRegistry(
        [
            _source(DLUBAL_SOURCE_ID, tool_name="search_dlubal_knowledge", terms=("rfem",)),
            _source("company_wood", tool_name="search_company_wood_knowledge", terms=("木结构",)),
        ]
    )

    update = request_knowledge_retrieval(
        {
            "knowledge_query": "RFEM 木结构凉亭",
            "knowledge_selected_source_ids": [DLUBAL_SOURCE_ID, "company_wood"],
            "knowledge_attempts": 0,
        },
        registry,
    )

    message = update["messages"][0]
    assert isinstance(message, AIMessage)
    assert update["knowledge_attempts"] == 1
    _assert_no_legacy_dlubal_state(update)
    assert [call["name"] for call in message.tool_calls] == [
        "search_dlubal_knowledge",
        "search_company_wood_knowledge",
    ]
    assert {call["args"]["query"] for call in message.tool_calls} == {"RFEM 木结构凉亭"}


def test_grade_knowledge_results_aggregates_hits_without_legacy_dlubal_state():
    registry = KnowledgeSourceRegistry(
        [
            _source(DLUBAL_SOURCE_ID, tool_name="search_dlubal_knowledge", terms=("rfem",)),
            _source("company_wood", tool_name="search_company_wood_knowledge", terms=("木结构",)),
        ]
    )
    ai_message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "search_dlubal_knowledge",
                "args": {"query": "RFEM 木结构凉亭", "k": 5},
                "id": "knowledge-dlubal_rfem-1",
            },
            {
                "name": "search_company_wood_knowledge",
                "args": {"query": "RFEM 木结构凉亭", "k": 5},
                "id": "knowledge-company_wood-1",
            },
        ],
    )

    update = grade_knowledge_results(
        {
            "messages": [
                ai_message,
                ToolMessage(
                    content=_payload("RFEM 木结构凉亭", "RFEM 建模步骤", "RFEM.pdf p.10"),
                    name="search_dlubal_knowledge",
                    tool_call_id="knowledge-dlubal_rfem-1",
                ),
                ToolMessage(
                    content=_payload("RFEM 木结构凉亭", "木结构构造要求", "wood.pdf p.3"),
                    name="search_company_wood_knowledge",
                    tool_call_id="knowledge-company_wood-1",
                ),
            ],
            "knowledge_query": "RFEM 木结构凉亭",
            "knowledge_selected_source_ids": [DLUBAL_SOURCE_ID, "company_wood"],
        },
        registry,
    )

    assert update["knowledge_status"] == "relevant"
    assert [hit["source_id"] for hit in update["knowledge_results"]] == [
        DLUBAL_SOURCE_ID,
        "company_wood",
    ]
    assert update["last_knowledge_results"] == update["knowledge_results"]
    _assert_no_legacy_dlubal_state(update)
    assert route_after_knowledge_grade(update) == "knowledge_answer"


def test_rewrite_knowledge_query_uses_source_rewrite_suffixes():
    registry = KnowledgeSourceRegistry(
        [
            _source(
                DLUBAL_SOURCE_ID,
                tool_name="search_dlubal_knowledge",
                terms=("rfem",),
                rewrite_suffix="Dlubal RFEM 官方文档",
            ),
            _source(
                "company_wood",
                tool_name="search_company_wood_knowledge",
                terms=("木结构",),
                rewrite_suffix="公司木结构标准",
            ),
        ]
    )

    update = rewrite_knowledge_query(
        {
            "knowledge_query": "凉亭建模",
            "knowledge_selected_source_ids": [DLUBAL_SOURCE_ID, "company_wood"],
        },
        registry,
    )

    assert update["knowledge_query"] == "凉亭建模 Dlubal RFEM 官方文档 公司木结构标准"
    _assert_no_legacy_dlubal_state(update)
