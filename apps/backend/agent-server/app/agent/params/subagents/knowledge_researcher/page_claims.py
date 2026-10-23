"""Check explicit PDF page claims against the authoritative evidence ledger."""

from __future__ import annotations

import re
from collections.abc import Mapping

from app.agent.params.subagents.knowledge_researcher.schemas import SafeEvidence

_CITATION_RE = re.compile(r"\[([0-9a-f]{64}:[A-Za-z0-9_-]+)\]")
_PAGE_RE = re.compile(r"第\s*(\d{1,6})\s*(?:(?:至|到|[-—])\s*(\d{1,6}))?\s*页")
_PAGE_INDEX_RE = re.compile(r"\bpage_index\s*=\s*(\d{1,6})\b", re.IGNORECASE)
_BOUNDARY_RE = re.compile(r"[。；;\n]")
_CLAIM_WINDOW = 160


def _nearby_claims(text: str, citations: list[re.Match[str]], index: int) -> str:
    citation = citations[index]
    left_start = max(0, citation.start() - _CLAIM_WINDOW)
    left = text[left_start : citation.start()]
    boundary = tuple(_BOUNDARY_RE.finditer(left))
    if boundary:
        left = left[boundary[-1].end() :]
    if index and citations[index - 1].end() > citation.start() - len(left):
        # The preceding source in the same sentence owns its own page claims.
        left = ""
    right_end = min(len(text), citation.end() + _CLAIM_WINDOW)
    if index + 1 < len(citations):
        right_end = min(right_end, citations[index + 1].start())
    right = text[citation.end() : right_end]
    boundary = _BOUNDARY_RE.search(right)
    if boundary:
        right = right[: boundary.start()]
    return left + " " + right


def citation_page_claims_match(answer: str, ledger: Mapping[str, SafeEvidence]) -> bool:
    """Fail closed only for explicit nearby source-page/index claims.

    This does not judge answer semantics or unlabelled numerical values; the
    citation UI remains the authoritative source for page and excerpt data.
    """
    citations = list(_CITATION_RE.finditer(answer))
    for index, citation in enumerate(citations):
        evidence = ledger.get(citation.group(1))
        if evidence is None:
            return False
        claims = _nearby_claims(answer, citations, index)
        pages = tuple(_PAGE_RE.finditer(claims))
        indexes = tuple(_PAGE_INDEX_RE.finditer(claims))
        if not pages and not indexes:
            continue
        if evidence.page_index is None and evidence.page_range is None:
            return False
        first, last = evidence.page_range or (evidence.page_index, evidence.page_index)
        if first is None or last is None:
            return False
        for claim in pages:
            claimed_first = int(claim.group(1))
            claimed_last = int(claim.group(2) or claim.group(1))
            if claimed_first > claimed_last or not (
                first + 1 <= claimed_first <= claimed_last <= last + 1
            ):
                return False
        if any(
            evidence.page_index is None or int(claim.group(1)) != evidence.page_index
            for claim in indexes
        ):
            return False
    return True
