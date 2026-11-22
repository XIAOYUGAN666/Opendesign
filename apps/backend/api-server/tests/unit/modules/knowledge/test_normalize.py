from __future__ import annotations

import json
from pathlib import Path
from uuid import UUID

import pytest

from src.modules.knowledge.enums import KnowledgeErrorCategory
from src.modules.knowledge.ingestion.stages.chunk import KnowledgeChunker, update_chunk_coverage
from src.modules.knowledge.ingestion.stages.coverage import build_initial_coverage
from src.modules.knowledge.ingestion.stages.normalize import (
    AssetReference,
    MinerUNormalizationError,
    MinerUNormalizer,
    SegmentRepresentation,
)

FIXTURE = Path(__file__).resolve().parents[3] / "fixtures/knowledge/mineru-boundaries.json"
VERSION_ID = UUID("00000000-0000-0000-0000-000000000123")


@pytest.mark.parametrize(
    ("raw_type", "normalized_type"), [("ref_text", "reference"), ("aside_text", "aside")]
)
def test_mineru_flat_reference_and_aside_keep_original_page(raw_type, normalized_type):
    label = "Original source text."
    normalized = (
        MinerUNormalizer(VERSION_ID, {})
        .normalize(
            (
                SegmentRepresentation(
                    segment_id="segment-a",
                    source_format="content_list",
                    source_file="content_list.json",
                    blocks=[
                        {"type": raw_type, "page_idx": 0, "text": label, "bbox": [5, 10, 245, 35]}
                    ],
                    page_map={0: 14},
                    core_original_pages=frozenset({14}),
                ),
            )
        )
        .blocks
    )
    (block,) = normalized
    assert block.type == normalized_type
    assert block.text == label and block.page_index == 14
    assert block.bbox == (5, 10, 245, 35) and block.raw_block["type"] == raw_type


def test_merged_cross_page_table_keeps_raw_boundary_and_covers_both_pages() -> None:
    owner = {
        "type": "table",
        "page_idx": 0,
        "bbox": [100, 500, 900, 900],
        "table_body": "<table><tr><td>Grade</td><td>Value</td></tr><tr><td>A</td><td>42</td></tr></table>",
    }
    continuation = {
        "type": "table",
        "page_idx": 1,
        "bbox": [100, 100, 900, 300],
        "img_path": "",
        "table_caption": [],
        "table_footnote": [],
    }
    source = SegmentRepresentation(
        segment_id="segment-a",
        source_format="content_list",
        source_file="document_content_list.json",
        blocks=[owner, continuation],
        page_map={0: 8, 1: 9},
        core_original_pages=frozenset({8, 9}),
        table_merge_owner_ordinals={1: 0},
    )

    blocks = MinerUNormalizer(VERSION_ID, {}).normalize((source,)).blocks
    chunks = KnowledgeChunker(VERSION_ID).chunk(blocks)
    ledger = update_chunk_coverage(build_initial_coverage(blocks), blocks, chunks)

    assert len(chunks) == 1
    assert chunks[0].content == owner["table_body"]
    assert chunks[0].block_ids == (blocks[0].block_id, blocks[1].block_id)
    assert chunks[0].page_range == (8, 9)
    assert blocks[1].parent_block_id == blocks[0].block_id
    assert blocks[1].raw_block == continuation
    assert ledger.entries[1].chunk_ids == (chunks[0].chunk_id,)
    assert "cross_page_table_continuation" in ledger.entries[1].warnings


def test_merged_cross_page_paragraph_preserves_text_and_continuation_page() -> None:
    owner = {
        "type": "paragraph",
        "page_idx": 0,
        "bbox": [100, 800, 900, 900],
        "content": {"paragraph_content": ["The retained clause continues on the next page."]},
    }
    continuation = {
        "type": "paragraph",
        "page_idx": 1,
        "bbox": [100, 100, 900, 200],
        "content": {"paragraph_content": []},
    }
    source = SegmentRepresentation(
        segment_id="segment-a",
        source_format="content_list_v2",
        source_file="document_content_list_v2.json",
        blocks=[owner, continuation],
        page_map={0: 17, 1: 18},
        core_original_pages=frozenset({17, 18}),
        text_merge_owner_ordinals={1: 0},
    )

    blocks = MinerUNormalizer(VERSION_ID, {}).normalize((source,)).blocks
    chunks = KnowledgeChunker(VERSION_ID).chunk(blocks)
    ledger = update_chunk_coverage(build_initial_coverage(blocks), blocks, chunks)

    assert len(chunks) == 1
    assert chunks[0].content == "The retained clause continues on the next page."
    assert chunks[0].block_ids == (blocks[0].block_id, blocks[1].block_id)
    assert chunks[0].page_range == (17, 18)
    assert blocks[1].raw_block == continuation
    assert blocks[1].parent_block_id == blocks[0].block_id
    assert "cross_page_text_continuation" in ledger.entries[1].warnings


def _assets() -> dict[str, AssetReference]:
    return {
        name: AssetReference(relative_path=name, size_bytes=10, sha256=character * 64)
        for name, character in {
            "assets/image.png": "1",
            "assets/chart.png": "2",
            "assets/table.png": "3",
            "assets/formula.png": "4",
        }.items()
    }


def test_normalizes_every_boundary_losslessly_with_stable_relations() -> None:
    blocks = json.loads(FIXTURE.read_text("utf-8"))
    source = SegmentRepresentation(
        segment_id="segment-a",
        source_format="content_list_v2",
        source_file="content_list_v2.json",
        blocks=blocks,
        page_map={0: 10, 1: 11},
        core_original_pages=frozenset({10, 11}),
    )
    first = MinerUNormalizer(VERSION_ID, _assets()).normalize((source,))
    second = MinerUNormalizer(VERSION_ID, _assets()).normalize((source,))
    assert [item.model_dump(mode="json") for item in first.blocks] == [
        item.model_dump(mode="json") for item in second.blocks
    ]
    parents = [item for item in first.blocks if item.source_format == "content_list_v2"]
    assert len(parents) == len(blocks)
    assert parents[0].page_index == 10 and parents[-1].page_index == 11
    assert parents[0].bbox_coordinate_space == "normalized_1000"
    assert parents[0].next_block_id == parents[1].block_id
    assert parents[1].previous_block_id == parents[0].block_id
    image = next(item for item in parents if item.type == "image")
    children = [item for item in first.blocks if item.parent_block_id == image.block_id]
    assert children == []
    assert image.captions and image.footnotes
    assert image.raw_block == blocks[2]
    assert image.asset_refs[0].relative_path == "assets/image.png"
    known = next(item for item in parents if item.type == "index")
    assert known.text == "Index content"
    assert known.raw_block["custom"] == {"preserved": True}
    assert len(known.raw_block_sha256) == 64


def test_overlap_is_observed_but_only_core_owner_becomes_canonical() -> None:
    raw = [{"type": "text", "text": "overlap", "page_idx": 0}]
    overlap = SegmentRepresentation(
        segment_id="left",
        source_format="content_list",
        source_file="left_content_list.json",
        blocks=raw,
        page_map={0: 5},
        core_original_pages=frozenset({4}),
    )
    owner = SegmentRepresentation(
        segment_id="right",
        source_format="content_list",
        source_file="right_content_list.json",
        blocks=raw,
        page_map={0: 5},
        core_original_pages=frozenset({5}),
    )
    result = MinerUNormalizer(VERSION_ID, {}).normalize((overlap, owner))
    assert len(result.blocks) == 1
    assert result.blocks[0].page_index == 5
    assert len(result.overlap_observations) == 1
    assert result.overlap_observations[0].canonical_block_id == result.blocks[0].block_id


def test_overlap_only_merge_and_different_parses_keep_core_owner_blocks() -> None:
    overlap = SegmentRepresentation(
        segment_id="context",
        source_format="content_list",
        source_file="context.json",
        blocks=[
            {"type": "text", "text": "Merged context", "page_idx": 0},
            {"type": "text", "text": "", "page_idx": 1},
            {"type": "text", "text": "Core page four", "page_idx": 2},
        ],
        page_map={0: 5, 1: 6, 2: 4},
        core_original_pages=frozenset({4}),
        text_merge_owner_ordinals={1: 0},
    )
    owner = SegmentRepresentation(
        segment_id="owner",
        source_format="content_list",
        source_file="owner.json",
        blocks=[
            {"type": "text", "text": "Core page five", "page_idx": 0},
            {"type": "text", "text": "Core page six", "page_idx": 1},
        ],
        page_map={0: 5, 1: 6},
        core_original_pages=frozenset({5, 6}),
    )
    result = MinerUNormalizer(VERSION_ID, {}).normalize((overlap, owner))
    assert [(block.page_index, block.text) for block in result.blocks] == [
        (4, "Core page four"),
        (5, "Core page five"),
        (6, "Core page six"),
    ]
    assert not result.overlap_observations


def test_unknown_without_text_or_visual_fails_closed() -> None:
    source = SegmentRepresentation(
        segment_id="segment",
        source_format="middle",
        source_file="middle.json",
        blocks=[{"type": "future_binary", "opaque": {"value": 1}}],
        page_map={},
        core_original_pages=frozenset(),
    )
    with pytest.raises(MinerUNormalizationError) as raised:
        MinerUNormalizer(VERSION_ID, {}).normalize((source,))
    assert raised.value.category is KnowledgeErrorCategory.MINERU_OUTPUT_UNSUPPORTED


def test_higher_priority_raw_object_is_exact_while_lower_priority_enriches() -> None:
    selected_raw = {"type": "text", "text": "same", "page_idx": 0, "v2_only": True}
    v2 = SegmentRepresentation(
        segment_id="segment",
        source_format="content_list_v2",
        source_file="content_list_v2.json",
        blocks=[selected_raw],
        page_map={0: 3},
        core_original_pages=frozenset({3}),
    )
    fallback = SegmentRepresentation(
        segment_id="segment",
        source_format="content_list",
        source_file="content_list.json",
        blocks=[
            {
                "type": "text",
                "text": "same",
                "page_idx": 0,
                "bbox": [1, 2, 3, 4],
                "page_size": [100, 200],
            }
        ],
        page_map={0: 3},
        core_original_pages=frozenset({3}),
    )
    block = MinerUNormalizer(VERSION_ID, {}).normalize((v2, fallback)).blocks[0]
    assert block.source_format == "content_list_v2"
    assert block.raw_block == selected_raw
    assert block.bbox == (1.0, 2.0, 3.0, 4.0)
    assert block.page_size == (100.0, 200.0)


def test_standalone_source_image_is_used_when_provider_has_no_asset() -> None:
    source_image = AssetReference(
        relative_path="source/original.png", size_bytes=20, sha256="f" * 64
    )
    source = SegmentRepresentation(
        segment_id="image",
        source_format="content_list",
        source_file="content_list.json",
        blocks=[{"type": "image", "caption": ["Standalone"]}],
        page_map={},
        core_original_pages=frozenset(),
    )
    block = (
        MinerUNormalizer(VERSION_ID, {}, source_image=source_image).normalize((source,)).blocks[0]
    )
    assert block.asset_refs == (source_image,)


def test_content_list_code_body_and_caption_remain_searchable() -> None:
    source = SegmentRepresentation(
        segment_id="code",
        source_format="content_list",
        source_file="content_list.json",
        blocks=[
            {
                "type": "code",
                "code_body": "```python\nassert beam.ok\n```",
                "code_caption": ["Verification example"],
            }
        ],
        page_map={},
        core_original_pages=frozenset(),
    )

    blocks = MinerUNormalizer(VERSION_ID, {}).normalize((source,)).blocks

    assert blocks[0].text == "```python\nassert beam.ok\n```"
    assert blocks[0].text_format == "code"
    assert blocks[0].captions == ("Verification example",)
    assert len(blocks) == 1


def test_structured_webpage_title_and_paragraph_content_remain_searchable() -> None:
    raw_blocks = [
        {
            "type": "title",
            "content": {"title_content": "Herman Melville - Moby-Dick", "level": "1"},
        },
        {
            "type": "paragraph",
            "content": [{"c": "Availing himself of the mild summer-cool weather", "t": "text"}],
        },
    ]
    source = SegmentRepresentation(
        segment_id="web-page",
        source_format="content_list",
        source_file="content_list.json",
        blocks=raw_blocks,
        page_map={},
        core_original_pages=frozenset(),
    )

    blocks = MinerUNormalizer(VERSION_ID, {}).normalize((source,)).blocks

    assert [block.text for block in blocks] == [
        "Herman Melville - Moby-Dick",
        "Availing himself of the mild summer-cool weather",
    ]
    assert all(block.text_format == "plain" for block in blocks)
    assert [block.raw_block for block in blocks] == raw_blocks


def test_official_content_list_v2_fields_preserve_searchable_content_and_assets() -> None:
    raw_blocks = [
        {
            "type": "equation_interline",
            "content": {"math_content": "E = mc^2", "math_type": "latex"},
        },
        {"type": "code", "content": {"code_content": "assert beam.ok"}},
        {"type": "algorithm", "content": {"algorithm_content": "return beam"}},
        {
            "type": "list",
            "content": {
                "list_items": [
                    {"item_content": [{"type": "text", "content": "First"}]},
                    {"item_content": [{"type": "text", "content": "Second"}]},
                ]
            },
        },
        {
            "type": "page_footnote",
            "content": {"page_footnote_content": [{"type": "text", "content": "Source note"}]},
        },
        {
            "type": "image",
            "content": {
                "image_source": {"path": "assets/image.png"},
                "image_caption": [{"type": "text", "content": "Beam diagram"}],
            },
        },
        {
            "type": "table",
            "content": {
                "html": "<table><tr><td>42</td></tr></table>",
                "table_caption": [{"type": "text", "content": "Results"}],
            },
        },
    ]
    source = SegmentRepresentation(
        segment_id="v2",
        source_format="content_list_v2",
        source_file="content_list_v2.json",
        blocks=raw_blocks,
        page_map={},
        core_original_pages=frozenset(),
    )

    result = MinerUNormalizer(VERSION_ID, _assets()).normalize((source,))
    parents = [block for block in result.blocks if block.source_format == "content_list_v2"]

    assert [(block.type, block.text, block.text_format) for block in parents[:5]] == [
        ("equation", "E = mc^2", "latex"),
        ("code", "assert beam.ok", "code"),
        ("algorithm", "return beam", "code"),
        ("list", "First\nSecond", "plain"),
        ("page_footnote", "Source note", "plain"),
    ]
    assert parents[5].asset_refs == (_assets()["assets/image.png"],)
    assert parents[5].captions == ("Beam diagram",)
    assert parents[6].text == "<table><tr><td>42</td></tr></table>"
    assert parents[6].text_format == "html"
    assert parents[6].captions == ("Results",)


def test_office_list_retains_producer_prefix_and_indentation() -> None:
    raw = {
        "type": "list",
        "content": {
            "list_type": "text",
            "attribute": "ordered",
            "list_items": [
                {
                    "item_type": "text",
                    "ilevel": 0,
                    "prefix": "1.",
                    "item_content": [{"type": "text", "content": "Root"}],
                },
                {
                    "item_type": "text",
                    "ilevel": 1,
                    "prefix": "    -",
                    "item_content": [{"type": "text", "content": "Nested"}],
                },
            ],
        },
    }
    source = SegmentRepresentation(
        segment_id="office",
        source_format="content_list_v2",
        source_file="content_list_v2.json",
        blocks=[raw],
        page_map={},
        core_original_pages=frozenset(),
    )
    block = MinerUNormalizer(VERSION_ID, {}).normalize((source,)).blocks[0]
    assert block.text == "1. Root\n    - Nested"
