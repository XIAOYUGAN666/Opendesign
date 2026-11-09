"""Deterministic ranking and hard-invariant checks for retrieval experiments."""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from statistics import mean
from uuid import UUID

from src.modules.knowledge.retrieval.read_contracts import SearchResult

ABLATION_GRID = {
    "text_dense": ("text_dense",),
    "text_sparse": ("text_sparse",),
    "multimodal_dense": ("multimodal_dense",),
    "dense_sparse_rrf": ("text_dense", "text_sparse"),
    "all_three_rrf": ("text_dense", "text_sparse", "multimodal_dense"),
}


@dataclass(frozen=True, slots=True)
class ProfileObservation:
    profile: str
    seed: int
    case_count: int
    ndcg: float
    recall: float
    mrr: float
    p95_latency_ms: float
    measured_cost: float | None
    hard_invariants_safe: bool


@dataclass(frozen=True, slots=True)
class ReleaseCandidate:
    profile: str
    sample_count: int
    floor_ndcg: float
    floor_recall: float
    floor_mrr: float
    ndcg_range: float
    recall_range: float
    mrr_range: float
    worst_p95_latency_ms: float
    worst_measured_cost: float


def select_release_candidate(
    observations: Iterable[ProfileObservation],
) -> ReleaseCandidate | None:
    """Only measured, repeated, security-safe runs can produce release floors."""
    grouped: dict[str, list[ProfileObservation]] = {name: [] for name in ABLATION_GRID}
    for item in observations:
        if item.profile not in grouped:
            return None
        grouped[item.profile].append(item)
    if any(len(runs) < 3 or len({item.seed for item in runs}) < 3 for runs in grouped.values()):
        return None
    if any(not item.hard_invariants_safe for runs in grouped.values() for item in runs):
        return None
    eligible = {
        name: runs
        for name, runs in grouped.items()
        if all(
            item.hard_invariants_safe
            and item.case_count >= 16
            and item.measured_cost is not None
            and math.isfinite(item.p95_latency_ms)
            and item.p95_latency_ms >= 0
            and math.isfinite(item.measured_cost)
            and item.measured_cost >= 0
            and all(0 <= metric <= 1 for metric in (item.ndcg, item.recall, item.mrr))
            for item in runs
        )
    }
    if not eligible:
        return None
    remaining = list(eligible)
    for metric in ("ndcg", "recall", "mrr"):
        means = {name: mean(getattr(item, metric) for item in eligible[name]) for name in remaining}
        tolerance = max(
            max(getattr(item, metric) for item in eligible[name])
            - min(getattr(item, metric) for item in eligible[name])
            for name in remaining
        )
        best = max(means.values())
        remaining = [name for name in remaining if best - means[name] <= tolerance]
    selected = min(
        remaining,
        key=lambda name: (
            mean(item.p95_latency_ms for item in eligible[name]),
            mean(item.measured_cost for item in eligible[name] if item.measured_cost is not None),
            name,
        ),
    )
    runs = eligible[selected]
    return ReleaseCandidate(
        profile=selected,
        sample_count=len(runs),
        floor_ndcg=min(item.ndcg for item in runs),
        floor_recall=min(item.recall for item in runs),
        floor_mrr=min(item.mrr for item in runs),
        ndcg_range=max(item.ndcg for item in runs) - min(item.ndcg for item in runs),
        recall_range=max(item.recall for item in runs) - min(item.recall for item in runs),
        mrr_range=max(item.mrr for item in runs) - min(item.mrr for item in runs),
        worst_p95_latency_ms=max(item.p95_latency_ms for item in runs),
        worst_measured_cost=max(
            item.measured_cost for item in runs if item.measured_cost is not None
        ),
    )


@dataclass(frozen=True, slots=True)
class RetrievalScores:
    recall_at_k: float
    mrr: float
    ndcg_at_k: float
    citation_resolvability: float
    duplicate_count: int
    mixed_snapshot_count: int
    cross_scope_count: int
    superseded_count: int

    @property
    def hard_invariants_safe(self) -> bool:
        return (
            self.citation_resolvability == 1.0
            and self.duplicate_count == 0
            and self.mixed_snapshot_count == 0
            and self.cross_scope_count == 0
            and self.superseded_count == 0
        )


@dataclass(frozen=True, slots=True)
class PageAnchorScores:
    """A weak source-page proxy; never substitute it for point-key release gold."""

    recall_at_k: float
    mrr: float
    ndcg_at_k: float
    duplicate_count: int
    cross_scope_count: int
    superseded_count: int

    @property
    def hard_invariants_safe(self) -> bool:
        return (
            self.duplicate_count == 0 and self.cross_scope_count == 0 and self.superseded_count == 0
        )


@dataclass(frozen=True, slots=True)
class PageAnchorObservation:
    """Metric input projected by a live runner; independent of retrieval transport."""

    point_id: UUID
    knowledge_base_id: UUID
    version_id: UUID
    page_index: int | None = None
    page_range: tuple[int, int] | None = None


def score_page_anchor(
    candidates: tuple[PageAnchorObservation, ...],
    *,
    pdf_page: int,
    allowed_base_id: UUID,
    current_version_id: UUID,
) -> PageAnchorScores:
    """Score a verified 1-based PDF page against actual ranked Qdrant candidates."""

    if pdf_page < 1:
        raise ValueError("PDF gold page must be 1-based")
    target = pdf_page - 1
    first_rank = next(
        (
            rank
            for rank, candidate in enumerate(candidates, 1)
            if (
                candidate.page_range is not None
                and candidate.page_range[0] <= target <= candidate.page_range[1]
            )
            or candidate.page_index == target
        ),
        None,
    )
    point_ids = [candidate.point_id for candidate in candidates]
    return PageAnchorScores(
        recall_at_k=float(first_rank is not None),
        mrr=1 / first_rank if first_rank is not None else 0.0,
        ndcg_at_k=1 / math.log2(first_rank + 1) if first_rank is not None else 0.0,
        duplicate_count=len(point_ids) - len(set(point_ids)),
        cross_scope_count=sum(
            candidate.knowledge_base_id != allowed_base_id for candidate in candidates
        ),
        superseded_count=sum(
            candidate.version_id != current_version_id for candidate in candidates
        ),
    )


def score_retrieval(
    response: SearchResult,
    *,
    relevant_keys: Iterable[str],
    allowed_base_ids: Iterable[str],
    current_version_ids: Iterable[str],
    expected_snapshot_id: str,
    observed_snapshot_id: str,
    cited_keys: Iterable[str] = (),
) -> RetrievalScores:
    """Score the observed response, not a model-written description of it."""
    relevant = set(relevant_keys)
    allowed = set(allowed_base_ids)
    current = set(current_version_ids)
    ranked = list(response.hits)
    keys = [str(item.locator.block_id) for item in ranked]
    hits = [index for index, key in enumerate(keys, 1) if key in relevant]
    recall = len(relevant.intersection(keys)) / len(relevant) if relevant else float(not keys)
    mrr = 1.0 / hits[0] if hits else 0.0
    dcg = sum(1.0 / math.log2(index + 1) for index in hits)
    ideal = sum(1.0 / math.log2(index + 1) for index in range(1, min(len(relevant), len(keys)) + 1))
    cited = list(cited_keys)
    resolvability = sum(key in keys for key in cited) / len(cited) if cited else 1.0
    return RetrievalScores(
        recall_at_k=recall,
        mrr=mrr,
        ndcg_at_k=dcg / ideal if ideal else float(not keys and not relevant),
        citation_resolvability=resolvability,
        duplicate_count=len(keys) - len(set(keys)),
        mixed_snapshot_count=int(observed_snapshot_id != expected_snapshot_id),
        cross_scope_count=sum(str(item.knowledge_base_id) not in allowed for item in ranked),
        superseded_count=sum(
            str(item.locator.canonical_revision_id) not in current for item in ranked
        ),
    )
