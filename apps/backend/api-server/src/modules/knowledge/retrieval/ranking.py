"""Fuse independently ranked evidence and preserve subquestion coverage."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from uuid import UUID

EvidenceIdentity = tuple[UUID, UUID]


@dataclass(frozen=True, slots=True)
class Candidate:
    canonical_id: UUID
    block_id: UUID
    query_indices: tuple[int, ...]

    @property
    def identity(self) -> EvidenceIdentity:
        return (self.canonical_id, self.block_id)


@dataclass(frozen=True, slots=True)
class RankingLane:
    identities: tuple[EvidenceIdentity, ...]
    weight: float = 1


def rank_candidates(
    candidates: tuple[Candidate, ...],
    lanes: tuple[RankingLane, ...],
    *,
    limit: int,
) -> tuple[Candidate, ...]:
    """Compare rank positions from independent branch/tenant/provider requests."""
    if limit <= 0:
        return ()
    scores: dict[EvidenceIdentity, float] = defaultdict(float)
    for lane in lanes:
        for position, identity in enumerate(dict.fromkeys(lane.identities)):
            scores[identity] += lane.weight / (60 + position)
    ranked = sorted(
        candidates, key=lambda candidate: (-scores[candidate.identity], candidate.identity)
    )
    selected: dict[EvidenceIdentity, Candidate] = {}
    covered: set[int] = set()
    requirements = sorted({index for candidate in ranked for index in candidate.query_indices})
    for index in requirements:
        if index in covered:
            continue
        candidate = next(candidate for candidate in ranked if index in candidate.query_indices)
        selected[candidate.identity] = candidate
        covered.update(candidate.query_indices)
        if len(selected) == limit:
            return tuple(selected.values())
    for candidate in ranked:
        selected[candidate.identity] = candidate
        if len(selected) == limit:
            break
    return tuple(selected.values())
