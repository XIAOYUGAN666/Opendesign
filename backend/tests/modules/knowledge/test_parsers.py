from pathlib import Path

from app.modules.knowledge.ingestion.parsers.markdown import MarkdownParser
from app.modules.knowledge.ingestion.parsers.text import TextParser
from app.modules.knowledge.ingestion.parsers.url import UrlParser


def test_text_and_markdown_parsers_return_langchain_documents(tmp_path: Path):
    txt = tmp_path / "note.txt"
    md = tmp_path / "guide.md"
    txt.write_text("第一段\n第二段", encoding="utf-8")
    md.write_text("# 标题\n正文", encoding="utf-8")

    txt_doc = TextParser().parse(txt, metadata={"source_id": "s1"})[0]
    md_doc = MarkdownParser().parse(md, metadata={"source_id": "s2"})[0]

    assert txt_doc.page_content == "第一段\n第二段"
    assert txt_doc.metadata["source_id"] == "s1"
    assert md_doc.metadata["title"] == "标题"
    assert md_doc.page_content.startswith("# 标题")


def test_url_parser_extracts_readable_text(monkeypatch):
    class FakeResponse:
        def read(self):
            return (
                b"<html><head><title>Example</title></head>"
                b"<body><h1>Hello</h1><p>World</p></body></html>"
            )

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr("urllib.request.urlopen", lambda request, timeout=15: FakeResponse())

    docs = UrlParser().parse("https://example.com", metadata={"source_id": "url-1"})

    assert docs[0].metadata["title"] == "Example"
    assert "Hello" in docs[0].page_content
    assert "World" in docs[0].page_content
