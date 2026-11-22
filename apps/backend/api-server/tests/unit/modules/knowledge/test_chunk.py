from __future__ import annotations

import json
from itertools import pairwise
from pathlib import Path
from uuid import UUID

import pytest
import tiktoken

from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.ingestion.stages.chunk import (
    ChunkArtifactWriter,
    ChunkingError,
    KnowledgeChunker,
    chunks_jsonl,
    update_chunk_coverage,
)
from src.modules.knowledge.ingestion.stages.coverage import build_initial_coverage
from src.modules.knowledge.ingestion.stages.normalize import NormalizedBlock, TextFormat

FIXTURE = Path(__file__).parents[3] / "fixtures" / "knowledge" / "chunk-cases.json"


def test_formula_above_soft_budget_remains_one_complete_unit() -> None:
    text = "σ = N / A + " + "αβγ + " * 80 + "条件：N > 0"
    chunks = KnowledgeChunker(UUID(int=1), chunk_size=32, chunk_overlap=0).chunk(
        (_block(0, text, block_type="formula"),)
    )
    assert len(chunks) == 1
    assert chunks[0].content == text


def test_literal_model_sentinel_is_counted_as_ordinary_source() -> None:
    text = "source literal <|endoftext|> remains source"
    chunks = KnowledgeChunker(UUID(int=1)).chunk((_block(0, text),))
    assert chunks[0].content == text
    assert chunks[0].token_count == len(tiktoken.get_encoding("cl100k_base").encode_ordinary(text))


def test_text_split_checks_actual_decomposed_byte_ceiling_without_source_loss() -> None:
    from src.modules.knowledge.retrieval.profile import text_payload_nfd_bytes

    text = "木é\t" * 400
    chunker = KnowledgeChunker(
        UUID(int=1), chunk_size=1024, chunk_overlap=0, text_payload_byte_budget=180
    )
    parts = chunker.split_text(text)
    assert "".join(parts) == text
    assert all(text_payload_nfd_bytes(part) <= 180 for part in parts)
    assert all(chunker._count(part) <= 1024 for part in parts)


def test_final_pack_obeys_byte_limit_across_blocks() -> None:
    from src.modules.knowledge.retrieval.profile import text_payload_nfd_bytes

    blocks = tuple(_block(i, "木" * 20) for i in range(5))
    chunks = KnowledgeChunker(
        UUID(int=1), chunk_size=1024, chunk_overlap=128, text_payload_byte_budget=100
    ).chunk(blocks)
    assert all(text_payload_nfd_bytes(chunk.content) <= 100 for chunk in chunks)
    assert {item for chunk in chunks for item in chunk.block_ids} == {b.block_id for b in blocks}


def test_metadata_span_alignment_uses_only_provider_newline_boundaries() -> None:
    text = "before\fafter\u2028same line\n# Header\nnext\rline\n"
    chunks = KnowledgeChunker(UUID(int=1)).chunk((_block(0, text),))
    assert "".join(c.content for c in chunks) == text


@pytest.mark.parametrize("ending", ["```\n", ""])
def test_markdown_metadata_retains_exact_raw_spans(ending: str) -> None:
    text = (
        "  intro\t\n\n# One\n\n  α e\u0301\t\n---\n## Again\n```python\n\tx = 1  \n# not a heading\n"
        + ending
    )
    chunks = KnowledgeChunker(UUID(int=1), chunk_size=1024, chunk_overlap=0).chunk(
        (_block(0, text, text_format=TextFormat.MARKDOWN),)
    )
    assert "".join(c.content for c in chunks) == text
    assert any(c.section_path == ("Design", "One", "Again") for c in chunks)


def test_table_indivisible_row_retains_complete_context_and_following_row() -> None:
    row = "| " + "木" * 150 + " | 1 |"
    table = "| Member | Value |\n| --- | --- |\n" + row + "\n| end | 2 |"
    chunks = KnowledgeChunker(
        UUID(int=1), chunk_size=80, chunk_overlap=12, text_payload_byte_budget=180
    ).chunk((_block(0, table, block_type="table", text_format=TextFormat.MARKDOWN),))
    assert any(row in c.content for c in chunks)
    assert any("| end | 2 |" in c.content for c in chunks)
    assert all("Member schedule" in c.content and "| Member | Value |" in c.content for c in chunks)


def _block(
    ordinal: int,
    text: str | None,
    *,
    block_type: str = "text",
    text_format: TextFormat | None = TextFormat.PLAIN,
    section: tuple[str, ...] = ("Design",),
    page: int | None = 0,
    bbox: tuple[float, float, float, float] | None = None,
    asset: bool = False,
) -> NormalizedBlock:
    from src.modules.knowledge.ingestion.stages.normalize import AssetReference

    return NormalizedBlock(
        block_id=UUID(int=ordinal + 1),
        source_format="content_list",
        source_pointer=f"/segment/content_list.json/{ordinal}",
        type=block_type,
        page_index=page,
        bbox=bbox,
        section_path=section,
        reading_order=ordinal,
        text=text,
        text_format=text_format,
        asset_refs=(
            AssetReference(relative_path="assets/visual.png", size_bytes=3, sha256="a" * 64),
        )
        if asset
        else (),
        captions=("Member schedule",) if block_type == "table" else (),
        raw_block={"type": block_type, "text": text or ""},
        raw_block_sha256=f"{ordinal + 1:064x}",
    )


def test_does_not_merge_distinct_application_categories() -> None:
    blocks = (_block(0, "paragraph"), _block(1, "footnote", block_type="page_footnote"))
    chunks = KnowledgeChunker(UUID(int=100)).chunk(blocks)
    assert len(chunks) == 2
    assert all(len(chunk.block_ids) == 1 for chunk in chunks)


def test_chunks_mixed_text_by_openai_tokens_with_stable_retry_ids() -> None:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    text = "\n\n".join([fixture["mixed_engineering"]] * 120)
    blocks = (_block(0, text, page=2, bbox=(1, 2, 3, 4)),)
    chunker = KnowledgeChunker(UUID(int=99), chunk_size=80, chunk_overlap=12)
    first = chunker.chunk(blocks)
    retried = chunker.chunk(blocks)
    encoder = tiktoken.get_encoding("cl100k_base")

    assert len(first) > 2
    assert first == retried
    assert all(item.token_count == len(encoder.encode(item.content)) for item in first)
    assert all(item.token_count <= 80 for item in first)
    assert first[0].previous_chunk_id is None
    assert first[-1].next_chunk_id is None
    assert all(left.next_chunk_id == right.chunk_id for left, right in pairwise(first))
    assert all(right.previous_chunk_id == left.chunk_id for left, right in pairwise(first))
    assert all(item.page_range == (2, 2) for item in first)
    assert all(item.bbox_list == ((1.0, 2.0, 3.0, 4.0),) for item in first)


def test_markdown_headings_and_sections_never_merge() -> None:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    blocks = (
        _block(0, fixture["markdown"], text_format=TextFormat.MARKDOWN, section=("Loads",)),
        _block(1, "Resistance", section=("Checks",)),
    )
    chunks = KnowledgeChunker(UUID(int=100), chunk_size=800, chunk_overlap=120).chunk(blocks)

    assert {item.section_path for item in chunks} >= {
        ("Loads",),
        ("Loads", "Combination"),
        ("Checks",),
    }
    assert all(
        UUID(int=2) not in item.block_ids for item in chunks if item.section_path[0] == "Loads"
    )


def test_incompatible_types_are_atomic_and_table_chunks_repeat_context() -> None:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    table = (
        fixture["table"] + "\n" + "\n".join(f"| G{index} | {index} m |" for index in range(4, 70))
    )
    blocks = (
        _block(0, table, block_type="table", text_format=TextFormat.MARKDOWN),
        _block(1, fixture["formula"], block_type="formula", text_format=TextFormat.LATEX),
        _block(2, fixture["python"] * 20, block_type="code", text_format=TextFormat.CODE),
        _block(3, fixture["list"], block_type="list", text_format=TextFormat.MARKDOWN),
        _block(4, "Appendix header", block_type="header"),
    )
    chunks = KnowledgeChunker(UUID(int=101), chunk_size=90, chunk_overlap=12).chunk(blocks)
    table_chunks = [item for item in chunks if item.block_ids == (UUID(int=1),)]

    assert len(table_chunks) > 1
    assert all(
        item.content.startswith("Member schedule\n\n| Member | Length |") for item in table_chunks
    )
    assert all(item.token_count <= 90 for item in chunks)
    assert all(len(item.block_ids) == 1 for item in chunks)
    assert {item.text_format for item in chunks} >= {
        TextFormat.MARKDOWN,
        TextFormat.LATEX,
        TextFormat.CODE,
        TextFormat.PLAIN,
    }


def test_short_compatible_blocks_pack_without_crossing_section_and_keep_page_range() -> None:
    blocks = (
        _block(0, "alpha", page=1, bbox=(0, 0, 1, 1)),
        _block(1, "beta", page=2, bbox=(1, 1, 2, 2)),
        _block(2, "gamma", section=("Other",), page=3),
    )
    chunks = KnowledgeChunker(UUID(int=102), chunk_size=20, chunk_overlap=4).chunk(blocks)

    assert chunks[0].block_ids == (UUID(int=1), UUID(int=2))
    assert chunks[0].page_range == (1, 2)
    assert chunks[0].bbox_list == ((0.0, 0.0, 1.0, 1.0), (1.0, 1.0, 2.0, 2.0))
    assert chunks[1].block_ids == (UUID(int=3),)


def test_coverage_and_canonical_artifact_include_all_related_chunk_ids(tmp_path: Path) -> None:
    blocks = (
        _block(0, "alpha"),
        _block(1, None, block_type="image", text_format=None, asset=True),
    )
    chunks = KnowledgeChunker(UUID(int=103), chunk_size=800, chunk_overlap=120).chunk(blocks)
    ledger = update_chunk_coverage(build_initial_coverage(blocks), blocks, chunks)

    assert ledger.entries[0].chunk_ids == (chunks[0].chunk_id,)
    assert ledger.entries[1].chunk_ids == (chunks[1].chunk_id,)
    assert chunks[1].block_ids == (blocks[1].block_id,)
    assert chunks[1].content == "" and chunks[1].asset_refs == blocks[1].asset_refs
    assert ledger.entries[1].warnings == ("visual_point_pending",)
    assert ledger.entries[1].coverage_status == "pending"
    rendered = chunks_jsonl(chunks)
    assert rendered.endswith(b"\n")
    assert len(rendered.splitlines()) == len(chunks)

    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=103))
    written = ChunkArtifactWriter(
        ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ).write(ids, chunks, ledger)
    assert written.chunks.relative_path.as_posix() == "derived/chunks.jsonl"
    assert written.coverage.relative_path.as_posix() == "manifests/coverage.chunked.json"
    assert len(written.manifest.sha256) == 64


def test_truly_empty_mineru_text_is_preserved_without_fake_searchable_chunk() -> None:
    # The real MinerU normalizer represents an empty raw text string as None.
    blocks = (
        _block(0, "").model_copy(update={"text": None}),
        _block(1, "verified standard clause"),
    )
    chunks = KnowledgeChunker(UUID(int=104)).chunk(blocks)
    assert chunks
    assert all(UUID(int=1) not in chunk.block_ids for chunk in chunks)
    ledger = update_chunk_coverage(build_initial_coverage(blocks), blocks, chunks)
    assert ledger.entries[0].normalized_block_ids == (UUID(int=1),)
    assert ledger.entries[0].chunk_ids == ()
    assert ledger.entries[0].warnings == ("empty_source_text",)
    assert ledger.entries[1].chunk_ids


@pytest.mark.parametrize(
    ("block_type", "content"),
    [
        ("paragraph", {"paragraph_content": []}),
        ("index", {"list_items": [], "list_type": "text_list"}),
    ],
)
def test_empty_structured_mineru_text_does_not_block_chunking(block_type, content) -> None:
    empty = _block(0, None, block_type=block_type, text_format=None).model_copy(
        update={
            "captions": (),
            "raw_block": {"type": block_type, "page_idx": 0, "content": content},
        }
    )
    blocks = (empty, _block(1, "Evidence"))
    chunks = KnowledgeChunker(UUID(int=105)).chunk(blocks)
    assert [chunk.content for chunk in chunks] == ["Evidence"]
    ledger = update_chunk_coverage(build_initial_coverage(blocks), blocks, chunks)
    assert ledger.entries[0].warnings == ("empty_source_text",)
    with pytest.raises(ChunkingError, match="no searchable content"):
        KnowledgeChunker(UUID(int=105)).chunk(
            (empty.model_copy(update={"raw_block": {**empty.raw_block, "extra": "opaque"}}),)
        )


def test_mineru_table_without_body_or_image_fails_closed_instead_of_omitting_visual() -> None:
    # Observed on the handbook PDF: type=table, img_path="", no table_body.
    # Unlike a layout-only empty text item, its bbox may cover real table cells.
    block = _block(0, None, block_type="table", text_format=None).model_copy(
        update={
            "captions": (),
            "raw_block": {
                "type": "table",
                "bbox": [147, 82, 848, 272],
                "page_idx": 9,
                "img_path": "",
                "table_caption": [],
                "table_footnote": [],
            },
        }
    )
    with pytest.raises(ChunkingError, match="no searchable content"):
        KnowledgeChunker(UUID(int=105)).chunk((block,))


def test_nonempty_unchunked_boundary_still_fails_coverage() -> None:
    blocks = (_block(0, "must be searchable"),)
    with pytest.raises(ChunkingError):
        update_chunk_coverage(build_initial_coverage(blocks), blocks, ())


def test_empty_source_exception_rejects_unaccounted_raw_fields() -> None:
    empty_with_hidden_field = _block(0, "").model_copy(
        update={"text": None, "raw_block": {"type": "text", "text": "", "caption": "unindexed"}}
    )
    with pytest.raises(ChunkingError):
        KnowledgeChunker(UUID(int=105)).chunk((empty_with_hidden_field,))
