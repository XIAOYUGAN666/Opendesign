from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from src.modules.knowledge.ingestion.stages.normalize import NormalizedBlock

DeficitReason = Literal["source_page_unobserved", "provider_empty_boundary"]
_VISUAL_BOUNDARIES = frozenset({"image", "chart", "table", "formula", "equation"})


@dataclass(frozen=True, slots=True)
class MinerUDeficit:
    page_index: int
    reason: DeficitReason
    source_pointer: str | None = None
    raw_block_sha256: str | None = None


@dataclass(frozen=True, slots=True)
class MinerUDeficitReport:
    entries: tuple[MinerUDeficit, ...]

    @property
    def recovery_pages(self) -> tuple[int, ...]:
        return tuple(sorted({entry.page_index for entry in self.entries}))

    @property
    def has_semantic_deficit(self) -> bool:
        return bool(self.entries)


def audit_mineru_deficits(
    *, source_pages: frozenset[int], blocks: tuple[NormalizedBlock, ...]
) -> MinerUDeficitReport:
    """Compare original PDF pages with selected MinerU boundaries before indexing.

    A block-only ledger cannot observe pages that MinerU omitted entirely. This
    audit is deliberately separate from the raw-hash coverage ledger and does
    not make visual evidence equivalent to semantic extraction.
    """
    if not source_pages or source_pages != frozenset(range(len(source_pages))):
        raise ValueError("original PDF page ledger must be complete and zero-based")
    observed: set[int] = set()
    entries: list[MinerUDeficit] = []
    for block in blocks:
        page_index = block.page_index
        if page_index is None or page_index not in source_pages:
            raise ValueError("MinerU block is outside the original PDF page ledger")
        observed.add(page_index)
        if (
            block.type in _VISUAL_BOUNDARIES
            and not (block.text or "").strip()
            and not block.asset_refs
            and not any(item.strip() for item in (*block.captions, *block.footnotes))
        ):
            entries.append(
                MinerUDeficit(
                    page_index,
                    "provider_empty_boundary",
                    block.source_pointer,
                    block.raw_block_sha256,
                )
            )
    entries.extend(
        MinerUDeficit(page_index, "source_page_unobserved")
        for page_index in source_pages - observed
    )
    entries.sort(key=lambda item: (item.page_index, item.reason, item.source_pointer or ""))
    return MinerUDeficitReport(tuple(entries))
