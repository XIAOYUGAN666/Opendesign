from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

from langchain_core.documents import Document

from app.knowledge.tools import build_dlubal_knowledge_tool


def _settings(tmp_path: Path):
    return SimpleNamespace(
        admin_db_path=tmp_path / "admin.sqlite",
        dlubal_vectorstore_path=tmp_path / "missing-vectorstore",
        embedding_model="text-embedding-3-small",
    )


def _assert_answer_policy_requires_citations_and_refusal(payload: dict[str, object]):
    policy = str(payload["answer_policy"]).lower()

    assert "cite" in policy
    assert "refuse" in policy
    assert "unsupported" in policy
    assert "no hits" in policy or "no evidence" in policy


def test_dlubal_tool_returns_no_index_status(tmp_path: Path):
    tool = build_dlubal_knowledge_tool(_settings(tmp_path))

    payload = json.loads(tool.invoke({"query": "RFEM 6 荷载组合", "k": 3}))

    assert payload["status"] == "no_index"
    assert payload["query"] == "RFEM 6 荷载组合"
    assert payload["hits"] == []
    assert "索引" in payload["error"]
    _assert_answer_policy_requires_citations_and_refusal(payload)


def test_dlubal_tool_treats_empty_vectorstore_directory_as_no_index(
    monkeypatch, tmp_path: Path
):
    vectorstore_path = tmp_path / "vectorstore"
    vectorstore_path.mkdir()
    chroma_db_path = vectorstore_path / "chroma.sqlite3"

    class FakeEmbeddings:
        def __init__(self, model: str):
            raise AssertionError("empty vectorstore directory should not open embeddings")

    class FakeChroma:
        def __init__(self, **kwargs):
            chroma_db_path.write_text("", encoding="utf-8")
            raise AssertionError("empty vectorstore directory should not open Chroma")

    monkeypatch.setitem(
        sys.modules, "langchain_openai", SimpleNamespace(OpenAIEmbeddings=FakeEmbeddings)
    )
    monkeypatch.setitem(sys.modules, "langchain_chroma", SimpleNamespace(Chroma=FakeChroma))
    settings = _settings(tmp_path)
    settings.dlubal_vectorstore_path = vectorstore_path
    tool = build_dlubal_knowledge_tool(settings)

    payload = json.loads(tool.invoke({"query": "RFEM 6 荷载组合", "k": 3}))

    assert payload["status"] == "no_index"
    assert payload["hits"] == []
    assert "索引" in payload["error"]
    assert not chroma_db_path.exists()


def test_dlubal_tool_maps_missing_chroma_collection_to_no_index(
    monkeypatch, tmp_path: Path
):
    vectorstore_path = tmp_path / "vectorstore"
    vectorstore_path.mkdir()
    (vectorstore_path / "chroma.sqlite3").write_text("", encoding="utf-8")

    calls: list[dict[str, object]] = []

    class FakeEmbeddings:
        def __init__(self, model: str):
            calls.append({"embedding_model": model})

    class FakeChroma:
        def __init__(self, **kwargs):
            calls.append(kwargs)
            raise ValueError("Collection dlubal_knowledge does not exist")

    monkeypatch.setitem(
        sys.modules, "langchain_openai", SimpleNamespace(OpenAIEmbeddings=FakeEmbeddings)
    )
    monkeypatch.setitem(sys.modules, "langchain_chroma", SimpleNamespace(Chroma=FakeChroma))
    settings = _settings(tmp_path)
    settings.dlubal_vectorstore_path = vectorstore_path
    tool = build_dlubal_knowledge_tool(settings)

    payload = json.loads(tool.invoke({"query": "RFEM 6 荷载组合", "k": 3}))

    assert payload["status"] == "no_index"
    assert payload["hits"] == []
    assert "索引" in payload["error"]
    assert calls[1]["create_collection_if_not_exists"] is False


def test_dlubal_tool_returns_cited_hits(monkeypatch, tmp_path: Path):
    vectorstore_path = tmp_path / "vectorstore"
    vectorstore_path.mkdir()
    (vectorstore_path / "chroma.sqlite3").write_text("", encoding="utf-8")

    calls: list[dict[str, object]] = []

    class FakeEmbeddings:
        def __init__(self, model: str):
            calls.append({"embedding_model": model})

    class FakeChroma:
        def __init__(self, **kwargs):
            calls.append(kwargs)

        def similarity_search_with_score(self, query: str, k: int):
            assert query == "RSTAB 9 结果组合"
            assert k == 2
            return [
                (
                    Document(
                        page_content="结果组合用于组合不同荷载工况的分析结果。",
                        metadata={
                            "source_id": "pdf-1",
                            "source_type": "pdf",
                            "title": "RSTAB9用户手册",
                            "citation": "RSTAB9用户手册.pdf",
                            "page": 40,
                            "start_index": 128,
                        },
                    ),
                    0.123,
                )
            ]

    monkeypatch.setitem(sys.modules, "langchain_openai", SimpleNamespace(OpenAIEmbeddings=FakeEmbeddings))
    monkeypatch.setitem(sys.modules, "langchain_chroma", SimpleNamespace(Chroma=FakeChroma))
    settings = _settings(tmp_path)
    settings.dlubal_vectorstore_path = vectorstore_path
    tool = build_dlubal_knowledge_tool(settings)

    payload = json.loads(tool.invoke({"query": "RSTAB 9 结果组合", "k": 2}))

    assert payload["status"] == "ready"
    assert payload["query"] == "RSTAB 9 结果组合"
    assert payload["error"] is None
    assert payload["hits"] == [
        {
            "source_id": "pdf-1",
            "title": "RSTAB9用户手册",
            "type": "pdf",
            "citation": "RSTAB9用户手册.pdf p.41",
            "page": 40,
            "rank": 1,
            "score": 0.123,
            "chunk_id": "pdf-1:40:128",
            "content": "结果组合用于组合不同荷载工况的分析结果。",
        }
    ]
    _assert_answer_policy_requires_citations_and_refusal(payload)
    assert calls[0] == {"embedding_model": "text-embedding-3-small"}
    assert calls[1]["create_collection_if_not_exists"] is False
