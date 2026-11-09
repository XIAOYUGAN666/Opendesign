"""Deterministic ranking and hard-invariant checks for retrieval experiments."""

from __future__ import annotations

import math
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, stdev
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.modules.knowledge.integrations.qdrant import RecallPoint
from src.modules.knowledge.retrieval.contracts import SourceLocation
from src.modules.knowledge.retrieval.read_contracts import SearchResult

ABLATION_GRID = {
    "text_dense": ("text_dense",),
    "text_sparse": ("text_sparse",),
    "multimodal_dense": ("multimodal_dense",),
    "dense_sparse_rrf": ("text_dense", "text_sparse"),
    "all_three_rrf": ("text_dense", "text_sparse", "multimodal_dense"),
}

CONTEXT_BUDGETS = (50, 100, 200)


def fuse_observed_recall(
    lanes: tuple[tuple[RecallPoint, ...], ...],
    *,
    method: Literal["rrf", "dbsf"],
    budget: int,
) -> tuple[RecallPoint, ...]:
    """Compare the same observed candidates without another embedding request."""
    weights: dict[tuple[UUID, UUID], float] = {}
    points = {}
    for lane in lanes:
        visible = lane[:budget]
        raw = tuple(point.score for point in visible if point.score is not None)
        center = mean(raw) if raw else 0.0
        deviation = stdev(raw) if len(raw) > 1 else 0.0
        for index, point in enumerate(visible):
            key = point.canonical_id, point.representation_id
            if method == "rrf":
                score = 1 / (60 + index)
            elif point.score is None or deviation == 0:
                score = 0.5
            else:
                score = (point.score - (center - 3 * deviation)) / (6 * deviation)
            weights[key] = weights.get(key, 0.0) + score
            points[key] = point
    ranked = sorted(points, key=lambda key: (-weights[key], key))
    return tuple(points[key] for key in ranked[:budget])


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


class ContextAnchor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["text", "formula", "table", "image", "chart", "code", "auxiliary"]
    location: SourceLocation
    terms: tuple[str, ...] = ()
    visual_required: bool = False


class ContextGoldCase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    split: Literal["development", "held_out"]
    group: str
    format_family: Literal["pdf", "image", "word", "slides", "spreadsheet", "html"]
    question: str
    anchors: tuple[ContextAnchor, ...]


class ContextGold(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["knowledge-context-gold-v1"]
    source_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    cases: tuple[ContextGoldCase, ...]


def load_context_gold() -> ContextGold:
    return ContextGold.model_validate_json(
        Path(__file__).with_name("context_gold.json").read_bytes()
    )


@dataclass(frozen=True, slots=True)
class ContextObservation:
    identity: tuple[UUID, UUID]
    kind: str
    location: SourceLocation
    text: str
    verified_visual: bool

    def matches(self, anchor: ContextAnchor) -> bool:
        fields = anchor.location.model_dump(exclude_defaults=True)
        observed = self.location.model_dump()
        normalized = _normalized(self.text)
        return (
            self.kind == anchor.kind
            and all(observed.get(key) == value for key, value in fields.items())
            and all(_normalized(term) in normalized for term in anchor.terms)
            and (not anchor.visual_required or self.verified_visual)
        )


def _normalized(text: str) -> str:
    return "".join(
        unicodedata.normalize("NFKC", text)
        .casefold()
        .replace("φ", "phi")
        .replace("ϕ", "phi")
        .replace("varphi", "phi")
        .split()
    )


@dataclass(frozen=True, slots=True)
class ContextQualityReport:
    recall_at_k: float | None
    mrr: float | None
    ndcg_at_k: float | None
    exact_read_coverage: float | None
    delivery_coverage: float | None
    citation_resolvability: float
    withheld_unsupported: bool | None


def evaluate_context(
    anchors: tuple[ContextAnchor, ...],
    *,
    candidates: tuple[ContextObservation, ...],
    reads: tuple[ContextObservation, ...],
    delivered: frozenset[tuple[UUID, UUID]],
    k: int,
) -> ContextQualityReport:
    if k < 1:
        raise ValueError("candidate budget must be positive")
    resolvable = {item.identity for item in reads}
    resolution = len(delivered & resolvable) / len(delivered) if delivered else 1.0
    if not anchors:
        return ContextQualityReport(None, None, None, None, None, resolution, not delivered)

    def coverage(items: Iterable[ContextObservation]) -> float:
        observed = tuple(items)
        return sum(any(item.matches(anchor) for item in observed) for anchor in anchors) / len(
            anchors
        )

    covered: set[int] = set()
    ranks = []
    for rank, candidate in enumerate(candidates[:k], start=1):
        new = {index for index, anchor in enumerate(anchors) if candidate.matches(anchor)} - covered
        if new:
            covered.update(new)
            ranks.append(rank)
    ideal = sum(1 / math.log2(index + 1) for index in range(1, min(k, len(anchors)) + 1))
    return ContextQualityReport(
        recall_at_k=len(covered) / len(anchors),
        mrr=1 / ranks[0] if ranks else 0,
        ndcg_at_k=sum(1 / math.log2(rank + 1) for rank in ranks) / ideal,
        exact_read_coverage=coverage(reads),
        delivery_coverage=coverage(item for item in reads if item.identity in delivered),
        citation_resolvability=resolution,
        withheld_unsupported=None,
    )
