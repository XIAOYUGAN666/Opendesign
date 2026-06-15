from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

from langchain_core.documents import Document

import app.modules.knowledge.tools as knowledge_tools
from app.modules.knowledge.models import KnowledgeSource
from app.modules.knowledge.store import KnowledgeAdminStore
from app.modules.knowledge.tools import build_dlubal_knowledge_tool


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


def _seed_ready_admin_store(db_path: Path) -> None:
    KnowledgeAdminStore(db_path).upsert_sources(
        [
            KnowledgeSource(
                id="rfem-manual",
                type="pdf",
                path_or_url=str(db_path.parent / "RFEM6用户手册.pdf"),
                title="RFEM 6 用户手册",
                category="manual",
                enabled=True,
                status="indexed",
                content_hash="hash",
                chunk_count=3,
                last_indexed_at="2026-05-28T08:30:00+00:00",
            )
        ]
    )


def test_dlubal_tool_returns_no_index_status(tmp_path: Path):
    settings = _settings(tmp_path)
    _seed_ready_admin_store(settings.admin_db_path)
    tool = build_dlubal_knowledge_tool(settings)

    payload = json.loads(tool.invoke({"query": "RFEM 6 荷载组合", "k": 3}))

    assert payload["status"] == "no_index"
    assert payload["query"] == "RFEM 6 荷载组合"
    assert payload["hits"] == []
    assert "索引" in payload["error"]
    _assert_answer_policy_requires_citations_and_refusal(payload)


def test_dlubal_tool_treats_empty_vectorstore_directory_as_no_index(monkeypatch, tmp_path: Path):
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
    _seed_ready_admin_store(settings.admin_db_path)
    tool = build_dlubal_knowledge_tool(settings)

    payload = json.loads(tool.invoke({"query": "RFEM 6 荷载组合", "k": 3}))

    assert payload["status"] == "no_index"
    assert payload["hits"] == []
    assert "索引" in payload["error"]
    assert not chroma_db_path.exists()


def test_dlubal_tool_maps_missing_chroma_collection_to_no_index(monkeypatch, tmp_path: Path):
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
    _seed_ready_admin_store(settings.admin_db_path)
    tool = build_dlubal_knowledge_tool(settings)

    payload = json.loads(tool.invoke({"query": "RFEM 6 荷载组合", "k": 3}))

    assert payload["status"] == "no_index"
    assert payload["hits"] == []
    assert "索引" in payload["error"]
    assert calls[1]["create_collection_if_not_exists"] is False


def test_dlubal_tool_blocks_stale_admin_status_before_opening_chroma(monkeypatch, tmp_path: Path):
    vectorstore_path = tmp_path / "vectorstore"
    vectorstore_path.mkdir()
    (vectorstore_path / "chroma.sqlite3").write_text("", encoding="utf-8")
    settings = _settings(tmp_path)
    settings.dlubal_vectorstore_path = vectorstore_path
    KnowledgeAdminStore(settings.admin_db_path).upsert_sources(
        [
            KnowledgeSource(
                id="rfem-manual",
                type="pdf",
                path_or_url=str(tmp_path / "RFEM6用户手册.pdf"),
                title="RFEM 6 用户手册",
                category="manual",
                enabled=True,
                status="stale",
                content_hash="hash",
                chunk_count=3,
                last_indexed_at="2026-05-28T08:30:00+00:00",
            )
        ]
    )
    opened: list[str] = []

    class FakeEmbeddings:
        def __init__(self, model: str):
            opened.append("embeddings")
            raise AssertionError("stale admin status should not open embeddings")

    class FakeChroma:
        def __init__(self, **kwargs):
            opened.append("chroma")
            raise AssertionError("stale admin status should not open Chroma")

    monkeypatch.setitem(
        sys.modules, "langchain_openai", SimpleNamespace(OpenAIEmbeddings=FakeEmbeddings)
    )
    monkeypatch.setitem(sys.modules, "langchain_chroma", SimpleNamespace(Chroma=FakeChroma))
    tool = build_dlubal_knowledge_tool(settings)

    payload = json.loads(tool.invoke({"query": "RFEM 6 荷载组合", "k": 3}))

    assert payload["status"] == "no_index"
    assert payload["query"] == "RFEM 6 荷载组合"
    assert payload["hits"] == []
    assert "未就绪" in payload["error"] or "not ready" in payload["error"]
    assert "状态" in payload["error"]
    assert "stale" in payload["error"]
    assert opened == []


def test_dlubal_tool_returns_error_when_admin_status_check_fails(monkeypatch, tmp_path: Path):
    vectorstore_path = tmp_path / "vectorstore"
    vectorstore_path.mkdir()
    (vectorstore_path / "chroma.sqlite3").write_text("", encoding="utf-8")
    settings = _settings(tmp_path)
    settings.dlubal_vectorstore_path = vectorstore_path
    opened: list[str] = []

    class BrokenAdminStore:
        def __init__(self, db_path: Path):
            pass

        def get_knowledge_status(self):
            raise RuntimeError("admin db unavailable")

    class FakeEmbeddings:
        def __init__(self, model: str):
            opened.append("embeddings")
            raise AssertionError("failed admin check should not open embeddings")

    class FakeChroma:
        def __init__(self, **kwargs):
            opened.append("chroma")
            raise AssertionError("failed admin check should not open Chroma")

    monkeypatch.setattr(knowledge_tools, "KnowledgeAdminStore", BrokenAdminStore)
    monkeypatch.setitem(
        sys.modules, "langchain_openai", SimpleNamespace(OpenAIEmbeddings=FakeEmbeddings)
    )
    monkeypatch.setitem(sys.modules, "langchain_chroma", SimpleNamespace(Chroma=FakeChroma))
    tool = build_dlubal_knowledge_tool(settings)

    payload = json.loads(tool.invoke({"query": "RFEM 6 荷载组合", "k": 3}))

    assert payload["status"] == "error"
    assert payload["query"] == "RFEM 6 荷载组合"
    assert payload["hits"] == []
    assert "检查 Dlubal 知识索引状态失败" in payload["error"]
    assert "admin db unavailable" in payload["error"]
    assert opened == []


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

    monkeypatch.setitem(
        sys.modules,
        "langchain_openai",
        SimpleNamespace(OpenAIEmbeddings=FakeEmbeddings),
    )
    monkeypatch.setitem(sys.modules, "langchain_chroma", SimpleNamespace(Chroma=FakeChroma))
    settings = _settings(tmp_path)
    settings.dlubal_vectorstore_path = vectorstore_path
    _seed_ready_admin_store(settings.admin_db_path)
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


def test_dlubal_tool_filters_high_distance_scored_hits(monkeypatch, tmp_path: Path):
    vectorstore_path = tmp_path / "vectorstore"
    vectorstore_path.mkdir()
    (vectorstore_path / "chroma.sqlite3").write_text("", encoding="utf-8")

    class FakeEmbeddings:
        def __init__(self, model: str):
            pass

    class FakeChroma:
        def __init__(self, **kwargs):
            pass

        def similarity_search_with_score(self, query: str, k: int):
            return [
                (
                    Document(
                        page_content="许可证主题，但向量距离过大，不应作为回答依据。",
                        metadata={
                            "source_id": "pdf-1",
                            "citation": "RSTAB9用户手册.pdf",
                            "page": 3,
                        },
                    ),
                    9.0,
                )
            ]

    monkeypatch.setitem(
        sys.modules, "langchain_openai", SimpleNamespace(OpenAIEmbeddings=FakeEmbeddings)
    )
    monkeypatch.setitem(sys.modules, "langchain_chroma", SimpleNamespace(Chroma=FakeChroma))
    settings = _settings(tmp_path)
    settings.dlubal_vectorstore_path = vectorstore_path
    _seed_ready_admin_store(settings.admin_db_path)
    tool = build_dlubal_knowledge_tool(settings)

    payload = json.loads(tool.invoke({"query": "RSTAB 9 许可证怎么激活？", "k": 3}))

    assert payload["status"] == "no_hits"
    assert payload["hits"] == []
    assert "相关性不足" in payload["error"]
