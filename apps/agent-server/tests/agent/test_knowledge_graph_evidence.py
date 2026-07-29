import json

from langchain_core.documents import Document

import app.agent.params.subagents.knowledge_graph_researcher as module


def test_document_tool_deduplicates_bounds_and_sanitizes_evidence(monkeypatch) -> None:
    documents = [
        Document(
            page_content="EC5 requires a stability check." * 120,
            metadata={
                "source": "ec5.pdf",
                "chunk_id": "clause-1",
                "entity_ids": ["EC5"],
                "embedding": [0.1] * 1536,
                "password": "secret",
            },
        ),
        Document(
            page_content="EC5 requires a stability check." * 120,
            metadata={
                "source": "ec5.pdf",
                "chunk_id": "clause-1",
                "entity_ids": ["EC5"],
            },
        ),
        *[
            Document(
                page_content=f"evidence {number}" * 500,
                metadata={"source": f"document-{number}.pdf", "chunk_id": str(number)},
            )
            for number in range(2, 9)
        ],
    ]

    class FakeRetriever:
        def invoke(self, query: str) -> list[Document]:
            return documents

    monkeypatch.setattr(module, "_get_document_retriever", lambda: FakeRetriever())

    rendered = module.search_document_evidence.invoke({"query": "EC5 stability"})
    result = json.loads(rendered)

    assert result["status"] == "success"
    assert len(result["evidence"]) <= 5
    assert len(result["evidence"]) == len(
        {json.dumps(item, sort_keys=True) for item in result["evidence"]}
    )
    assert all(len(item["excerpt"]) <= 2000 for item in result["evidence"])
    assert len(rendered) <= 12000
    assert "embedding" not in rendered
    assert "secret" not in rendered
    assert "password" not in rendered


def test_document_tool_returns_no_evidence_for_an_empty_retriever(monkeypatch) -> None:
    class FakeRetriever:
        def invoke(self, query: str) -> list[Document]:
            return []

    monkeypatch.setattr(module, "_get_document_retriever", lambda: FakeRetriever())

    rendered = module.search_document_evidence.invoke({"query": "missing"})
    result = json.loads(rendered)

    assert result == {
        "status": "no_evidence",
        "tool": "search_document_evidence",
        "answer": "No matching evidence was found.",
        "evidence": [],
        "limitations": ["The knowledge graph returned no matching evidence."],
        "error_code": None,
    }
