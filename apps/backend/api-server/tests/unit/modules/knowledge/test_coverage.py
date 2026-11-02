from __future__ import annotations

import json
from pathlib import Path
from uuid import UUID

from src.modules.knowledge.artifacts.store import ArtifactIds, ArtifactStore
from src.modules.knowledge.ingestion.stages.coverage import (
    NormalizationArtifactWriter,
    build_initial_coverage,
    coverage_json,
    normalized_jsonl,
)
from src.modules.knowledge.ingestion.stages.normalize import (
    MinerUNormalizer,
    SegmentRepresentation,
)


def test_initial_coverage_accounts_for_every_normalized_boundary_canonically(
    tmp_path: Path,
) -> None:
    source = SegmentRepresentation(
        segment_id="segment",
        source_format="content_list",
        source_file="content_list.json",
        blocks=[
            {"type": "text", "text": "alpha", "page_idx": 0},
            {"type": "header", "text": "header", "page_idx": 0},
            {"type": "index", "text": "index content", "page_idx": 0},
        ],
        page_map={0: 0},
        core_original_pages=frozenset({0}),
    )
    blocks = MinerUNormalizer(UUID(int=7), {}).normalize((source,)).blocks
    ledger = build_initial_coverage(blocks)
    assert len(ledger.entries) == len(blocks)
    assert all(item.coverage_status == "pending" for item in ledger.entries)
    assert all(not item.chunk_ids and not item.qdrant_point_ids for item in ledger.entries)
    rendered = coverage_json(ledger)
    assert rendered.endswith(b"\n")
    assert json.loads(rendered)["schemaVersion"] == 1
    lines = normalized_jsonl(blocks).splitlines()
    assert len(lines) == len(blocks)
    assert all(json.loads(line)["raw_block"] for line in lines)
    ids = ArtifactIds(UUID(int=1), UUID(int=2), UUID(int=7))
    artifacts = NormalizationArtifactWriter(
        ArtifactStore(tmp_path / "knowledge", max_source_bytes=1024)
    ).write(ids, blocks, ledger)
    assert len(artifacts.manifest.sha256) == 64
    assert list(
        (tmp_path / "knowledge" / "artifacts" / str(ids.knowledge_base_id)).rglob(
            "normalized-blocks.jsonl"
        )
    )


def test_coverage_records_overlap_dedupe_provenance() -> None:
    raw = [{"type": "text", "text": "same", "page_idx": 0}]
    result = MinerUNormalizer(UUID(int=8), {}).normalize(
        (
            SegmentRepresentation(
                segment_id="overlap",
                source_format="content_list",
                source_file="overlap.json",
                blocks=raw,
                page_map={0: 2},
                core_original_pages=frozenset({1}),
            ),
            SegmentRepresentation(
                segment_id="owner",
                source_format="content_list",
                source_file="owner.json",
                blocks=raw,
                page_map={0: 2},
                core_original_pages=frozenset({2}),
            ),
        )
    )
    ledger = build_initial_coverage(result.blocks, result.overlap_observations)
    assert ledger.entries[0].warnings == ("overlap_non_owner:/overlap/overlap.json/0",)
