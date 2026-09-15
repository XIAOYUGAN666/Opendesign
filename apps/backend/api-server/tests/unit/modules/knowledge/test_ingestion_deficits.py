from __future__ import annotations

import hashlib
import json
from uuid import UUID

from src.modules.knowledge.ingestion.stages.deficits import audit_mineru_deficits
from src.modules.knowledge.ingestion.stages.normalize import NormalizedBlock


def _block(*, page: int, kind: str, text: str | None = None) -> NormalizedBlock:
    raw: dict[str, object] = {"type": kind, "page_idx": page}
    if text is not None:
        raw["text"] = text
    raw_sha = hashlib.sha256(
        json.dumps(raw, separators=(",", ":"), sort_keys=True).encode()
    ).hexdigest()
    return NormalizedBlock(
        block_id=UUID(int=page + 1),
        source_format="content_list_v2",
        source_pointer=f"/blocks/{page}",
        type=kind,
        page_index=page,
        reading_order=page,
        text=text,
        raw_block=raw,
        raw_block_sha256=raw_sha,
    )


def test_audit_targets_bodyless_table_and_wholly_unobserved_source_page() -> None:
    # Mutations caught: ignoring provider-empty tables or deriving page coverage
    # solely from returned blocks would lose PDF pages 1 and 3.
    report = audit_mineru_deficits(
        source_pages=frozenset({0, 1, 2, 3}),
        blocks=(_block(page=0, kind="text", text="前言"), _block(page=2, kind="table")),
    )

    assert [(item.page_index, item.reason) for item in report.entries] == [
        (1, "source_page_unobserved"),
        (2, "provider_empty_boundary"),
        (3, "source_page_unobserved"),
    ]
    assert report.recovery_pages == (1, 2, 3)
    assert report.has_semantic_deficit


def test_audit_does_not_treat_exact_empty_text_as_visual_deficit() -> None:
    report = audit_mineru_deficits(
        source_pages=frozenset({0}),
        blocks=(_block(page=0, kind="text", text=""),),
    )
    assert report.entries == ()
    assert report.recovery_pages == ()


def test_audit_rejects_block_outside_authoritative_pdf_pages() -> None:
    try:
        audit_mineru_deficits(
            source_pages=frozenset({0}),
            blocks=(_block(page=1, kind="table"),),
        )
    except ValueError:
        pass
    else:
        raise AssertionError("out-of-source MinerU page was accepted")
