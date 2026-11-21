from uuid import UUID

import pytest

from src.modules.knowledge.ingestion.chunking.registry import resolve_template
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunker
from src.modules.knowledge.ingestion.stages.normalize import AssetReference, TextFormat
from tests.unit.modules.knowledge.test_chunk import _block


@pytest.mark.parametrize(
    ("filename", "library", "override", "expected"),
    [
        ("manual.pdf", "general", "manual", "manual"),
        ("code.doc", "laws", "qa", "laws"),
        ("faq.docx", "laws", "qa", "qa"),
        ("report.docx", "paper", None, "general"),
        ("report.pdf", "paper", None, "paper"),
        ("slides.ppt", "general", None, "presentation"),
        ("slides.pptx", "laws", "paper", "presentation"),
        ("rows.xlsx", "laws", None, "general"),
        ("rows.xls", "general", "table", "table"),
        ("faq.xlsx", "general", "qa", "qa"),
        ("picture.jp2", "laws", None, "picture"),
        ("picture.png", "general", None, "general"),
        ("web.html", "book", "table", "book"),
        ("web.htm", "general", "manual", "general"),
    ],
)
def test_dispatch_uses_ragflow_compatibility_and_fallback(filename, library, override, expected):
    assert resolve_template(filename, library, override).name == expected


def test_general_configuration_is_frozen_and_honors_original_token_budget():
    plan = resolve_template("profile.pdf")
    assert (plan.token_budget, plan.overlap_percent) == (512, 0)
    assert plan.delimiters == "\n ! ? ; 。 ； ！ ？"
    chunks = KnowledgeChunker.for_template(UUID(int=1), plan).chunk(
        tuple(_block(i, f"Field {i}: " + "材料条件。" * 300) for i in range(4))
    )
    assert len(chunks) > 4
    assert all(chunk.token_count <= 512 for chunk in chunks)
    assert {source for chunk in chunks for source in chunk.block_ids} == {
        _block(i, "content").block_id for i in range(4)
    }


def test_presentation_emits_one_chunk_for_each_source_page():
    version = UUID(int=1)
    source = (
        _block(0, "Slide one title").model_copy(update={"page_index": 0}),
        _block(1, "Slide one body").model_copy(update={"page_index": 0}),
        _block(2, "Slide two").model_copy(update={"page_index": 1}),
    )
    chunks = KnowledgeChunker.for_template(version, resolve_template("deck.pptx")).chunk(source)
    assert [item.page_range for item in chunks] == [(0, 0), (1, 1)]
    assert chunks[0].block_ids == (source[0].block_id, source[1].block_id)
    assert chunks[0].next_chunk_id == chunks[1].chunk_id


def test_one_preserves_complete_cross_page_source_without_split():
    source = (
        _block(0, "材料。" * 800).model_copy(update={"page_index": 0}),
        _block(1, "Second page").model_copy(update={"page_index": 1}),
    )
    (chunk,) = KnowledgeChunker.for_template(
        UUID(int=1), resolve_template("book.pdf", "one")
    ).chunk(source)
    assert chunk.page_range == (0, 1)
    assert chunk.token_count > 512
    assert chunk.block_ids == tuple(block.block_id for block in source)


def test_table_expands_rows_and_preserves_header_and_source():
    table = _block(
        0,
        "| Grade | Span |\n| --- | --- |\n| A | 10 m |\n| B | 12 m |",
        block_type="table",
    )
    chunks = KnowledgeChunker.for_template(
        UUID(int=1), resolve_template("values.xlsx", "table")
    ).chunk((table,))
    assert len(chunks) == 2
    assert all(
        "Grade" in chunk.content and chunk.block_ids == (table.block_id,) for chunk in chunks
    )
    assert "10 m" in chunks[0].content and "12 m" not in chunks[0].content
    assert "12 m" in chunks[1].content


def test_qa_emits_each_pair_and_includes_both_source_blocks():
    source = (
        _block(0, "Question: Which span?"),
        _block(1, "Answer: 12 m."),
        _block(2, "Question: Which grade?"),
        _block(3, "Answer: Grade A."),
    )
    chunks = KnowledgeChunker.for_template(UUID(int=1), resolve_template("faq.docx", "qa")).chunk(
        source
    )
    assert [item.content for item in chunks] == [
        "Question: Which span?\tAnswer: 12 m.",
        "Question: Which grade?\tAnswer: Grade A.",
    ]
    assert chunks[0].block_ids == (source[0].block_id, source[1].block_id)


def test_laws_uses_heading_level_without_dropping_unnumbered_source():
    version = UUID(int=1)
    source = (
        _block(0, "Scope before chapters"),
        _block(1, "第一章 总则", block_type="title"),
        _block(2, "第一节 适用范围", block_type="title"),
        _block(3, "Service conditions for structural members."),
        _block(4, "第二节 材料", block_type="title"),
        _block(5, "Material grade A."),
    )
    chunks = KnowledgeChunker.for_template(version, resolve_template("standard.pdf", "laws")).chunk(
        source
    )
    assert [item.section_path for item in chunks] == [
        (),
        ("第一章 总则", "第一节 适用范围"),
        ("第一章 总则", "第二节 材料"),
    ]
    assert chunks[0].content == "Scope before chapters"
    assert chunks[1].content == "Service conditions for structural members."
    assert source[2].block_id in chunks[1].block_ids


def test_paper_keeps_parser_title_with_body_and_retains_neighbor_order():
    section = (
        _block(0, "Introduction", block_type="title"),
        _block(1, "Introduction body"),
        _block(2, "Methods", block_type="title"),
        _block(3, "Methods body"),
    )
    chunks = KnowledgeChunker.for_template(
        UUID(int=1), resolve_template("article.pdf", "paper")
    ).chunk(section)
    assert [chunk.content for chunk in chunks] == [
        "Introduction\n\nIntroduction body",
        "Methods\n\nMethods body",
    ]
    assert chunks[1].previous_chunk_id == chunks[0].chunk_id


def test_provider_html_table_rows_keep_title_and_footnotes():
    table = _block(
        0,
        "<table><caption>Test values</caption>"
        "<thead><tr><th>Grade</th><th>Span</th></tr></thead>"
        "<tbody><tr><td>A</td><td>10 m</td></tr><tr><td>B</td><td>12 m</td></tr></tbody>"
        "<tfoot><tr><td>Dry service</td></tr></tfoot></table>",
        block_type="table",
    ).model_copy(update={"text_format": TextFormat.HTML})
    chunks = KnowledgeChunker.for_template(
        UUID(int=1), resolve_template("values.xlsx", "table")
    ).chunk((table,))
    assert len(chunks) == 2
    assert "10 m" in chunks[0].content and "12 m" not in chunks[0].content
    assert all(
        "Test values" in chunk.content and "Dry service" in chunk.content for chunk in chunks
    )


def test_picture_keeps_original_media_when_there_is_no_ocr():
    image = _block(0, "", block_type="image").model_copy(
        update={
            "asset_refs": (
                AssetReference(relative_path="source/original.webp", size_bytes=4, sha256="0" * 64),
            )
        }
    )
    (chunk,) = KnowledgeChunker.for_template(
        UUID(int=1), resolve_template("image.webp", "laws")
    ).chunk((image,))
    assert chunk.block_ids == (image.block_id,)
    assert chunk.content == "" and chunk.token_count == 0
