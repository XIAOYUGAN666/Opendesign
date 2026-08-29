from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence

from langchain_core.documents import Document
from langchain_core.tools import tool
from openai import APIStatusError

from app.agent.params.subagents.knowledge_graph.config import (
    CYPHER_TOP_K as _CYPHER_TOP_K,
    MAX_EVIDENCE_ITEMS as _MAX_EVIDENCE_ITEMS,
    MAX_EXCERPT_CHARS as _MAX_EXCERPT_CHARS,
    MAX_TOOL_RESULT_CHARS as _MAX_TOOL_RESULT_CHARS,
)
from app.agent.params.subagents.knowledge_graph.retrieval import (
    _get_community_retriever,
    _get_cypher_chain,
    _get_document_retriever,
    _get_entity_retriever,
    _get_graph_retriever,
)
from app.agent.params.subagents.knowledge_graph.schemas import (
    GraphQueryToolResult as _GraphQueryToolResult,
    ResearchEvidence,
    ToolResult as _ToolResult,
)


def _unavailable_tool_result(tool_name: str) -> str:
    return _ToolResult(
        status="unavailable",
        tool=tool_name,
        answer="Knowledge graph retrieval is unavailable.",
        limitations=["The requested retriever has not been initialized."],
        error_code="retriever_unavailable",
    ).model_dump_json()


def _bounded_string(value: object, limit: int) -> str:
    return str(value).strip()[:limit]


def _metadata_values(value: object) -> list[str]:
    values = value if isinstance(value, (list, tuple, set)) else [value]
    return [
        _bounded_string(item, 96)
        for item in values
        if item is not None and _bounded_string(item, 96)
    ][:8]


def _evidence_from_document(document: Document) -> ResearchEvidence:
    metadata: Mapping[str, object] = document.metadata
    source = (
        metadata.get("source")
        or metadata.get("file_name")
        or metadata.get("fileName")
        or "knowledge graph"
    )
    chunk_ids = _metadata_values(
        metadata.get("chunk_ids", metadata.get("chunk_id", metadata.get("id")))
    )
    entity_ids = _metadata_values(
        metadata.get("entity_ids", metadata.get("entity_id"))
    )
    return ResearchEvidence(
        source=_bounded_string(source, 256),
        chunk_ids=chunk_ids,
        entity_ids=entity_ids,
        excerpt=document.page_content[:_MAX_EXCERPT_CHARS],
    )


def _build_tool_result(
    tool_name: str,
    documents: Sequence[Document],
) -> _ToolResult:
    evidence: list[ResearchEvidence] = []
    seen: set[tuple[str, tuple[str, ...], tuple[str, ...], str]] = set()
    for document in documents:
        item = _evidence_from_document(document)
        key = (item.source, tuple(item.chunk_ids), tuple(item.entity_ids), item.excerpt)
        if key in seen:
            continue
        seen.add(key)
        evidence.append(item)
        if len(evidence) == _MAX_EVIDENCE_ITEMS:
            break

    if not evidence:
        return _ToolResult(
            status="no_evidence",
            tool=tool_name,
            answer="No matching evidence was found.",
            limitations=["The knowledge graph returned no matching evidence."],
        )

    result = _ToolResult(
        status="success",
        tool=tool_name,
        answer=f"Found {len(evidence)} evidence item(s).",
        evidence=evidence,
    )
    while len(result.model_dump_json()) > _MAX_TOOL_RESULT_CHARS and result.evidence:
        result.evidence.pop()
    if result.evidence:
        result.answer = f"Found {len(result.evidence)} evidence item(s)."
        return result
    return _ToolResult(
        status="no_evidence",
        tool=tool_name,
        answer="No matching evidence was found.",
        limitations=["The matching evidence exceeded the response budget."],
    )


def _run_retriever(
    tool_name: str,
    retriever_factory: Callable[[], object],
    query: str,
) -> str:
    try:
        retriever = retriever_factory()
        documents = retriever.invoke(query)
    except ValueError:
        return _unavailable_tool_result(tool_name)
    if not isinstance(documents, Sequence) or isinstance(documents, (str, bytes)):
        return _unavailable_tool_result(tool_name)
    return _build_tool_result(
        tool_name,
        [document for document in documents if isinstance(document, Document)],
    ).model_dump_json()


def _bounded_record_value(value: object) -> object:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value[:1000]
    if isinstance(value, Mapping):
        return {
            _bounded_string(key, 80): _bounded_record_value(item)
            for key, item in list(value.items())[:20]
        }
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return [_bounded_record_value(item) for item in value[:20]]
    return _bounded_string(value, 1000)


def _bounded_records(value: object) -> list[dict[str, object]]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return []
    return [
        {
            _bounded_string(key, 80): _bounded_record_value(item)
            for key, item in record.items()
        }
        for record in value[:_CYPHER_TOP_K]
        if isinstance(record, Mapping)
    ]


def _cypher_from_intermediate_steps(value: object) -> str | None:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return None
    for step in value:
        if isinstance(step, Mapping) and isinstance(step.get("query"), str):
            return step["query"][:2000]
    return None


def _run_cypher_query(query: str) -> str:
    try:
        output = _get_cypher_chain().invoke({"query": query})
    except (APIStatusError, ValueError):
        return _unavailable_tool_result("query_knowledge_graph")
    if not isinstance(output, Mapping):
        return _unavailable_tool_result("query_knowledge_graph")

    records = _bounded_records(output.get("result"))
    cypher = _cypher_from_intermediate_steps(output.get("intermediate_steps"))
    if not records:
        return _GraphQueryToolResult(
            status="no_evidence",
            tool="query_knowledge_graph",
            answer="The graph query returned no records.",
            limitations=["The graph query returned no matching records."],
            records=[],
            cypher=cypher,
        ).model_dump_json()

    excerpt = json.dumps(records, ensure_ascii=False)[:_MAX_EXCERPT_CHARS]
    result = _GraphQueryToolResult(
        status="success",
        tool="query_knowledge_graph",
        answer=f"The graph query returned {len(records)} record(s).",
        evidence=[ResearchEvidence(source="knowledge graph query", excerpt=excerpt)],
        records=records,
        cypher=cypher,
    )
    while len(result.model_dump_json()) > _MAX_TOOL_RESULT_CHARS and result.records:
        result.records.pop()
    result.evidence[0].excerpt = json.dumps(result.records, ensure_ascii=False)[
        :_MAX_EXCERPT_CHARS
    ]
    if result.records:
        result.answer = f"The graph query returned {len(result.records)} record(s)."
        return result.model_dump_json()
    return _GraphQueryToolResult(
        status="no_evidence",
        tool="query_knowledge_graph",
        answer="The graph query response exceeded the response budget.",
        limitations=["The graph query response exceeded the response budget."],
        cypher=cypher,
    ).model_dump_json()

@tool
def search_document_evidence(query: str) -> str:
    """Search completed source chunks for definitions, clauses, quotations, and citations."""
    return _run_retriever(
        "search_document_evidence",
        _get_document_retriever,
        query,
    )


@tool
def search_graph_evidence(query: str) -> str:
    """Search completed source chunks and expand their entity relationships by at most two hops."""
    return _run_retriever(
        "search_graph_evidence",
        _get_graph_retriever,
        query,
    )


@tool
def search_entity_neighborhood(query: str) -> str:
    """Search an entity and its bounded local neighborhood when entity embeddings are available."""
    return _run_retriever(
        "search_entity_neighborhood",
        _get_entity_retriever,
        query,
    )


@tool
def search_community_evidence(query: str) -> str:
    """Search cross-document community summaries when community data is available."""
    return _run_retriever(
        "search_community_evidence",
        _get_community_retriever,
        query,
    )


@tool
def query_knowledge_graph(query: str) -> str:
    """Answer exact graph questions from a natural-language question, never raw Cypher."""
    return _run_cypher_query(query)

def _create_tools() -> list[object]:
    return [
        search_document_evidence,
        search_graph_evidence,
        search_entity_neighborhood,
        search_community_evidence,
        query_knowledge_graph,
    ]

