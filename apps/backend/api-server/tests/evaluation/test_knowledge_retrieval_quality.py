from dataclasses import replace
from hashlib import sha256
from uuid import NAMESPACE_OID, UUID, uuid5

import pytest

from src.modules.knowledge.retrieval.read_contracts import SearchHit, SearchRequest, SearchResult
from tests.evaluation.knowledge_retrieval.harness import (
    ABLATION_GRID,
    PageAnchorObservation,
    ProfileObservation,
    score_page_anchor,
    score_retrieval,
    select_release_candidate,
)

BASE = UUID("00000000-0000-0000-0000-000000000001")
VERSION = UUID("00000000-0000-0000-0000-000000000002")
SNAPSHOT = sha256(b"synthetic eval snapshot").hexdigest()


def evidence_key(value: str) -> str:
    return str(uuid5(NAMESPACE_OID, value))


def response(keys: list[str], *, version: UUID = VERSION) -> SearchResult:
    hits = tuple(
        SearchHit.model_validate(
            {
                "locator": {
                    "blockId": evidence_key(key),
                    "canonicalRevisionId": str(version),
                    "location": {"kind": "page", "physicalPage": 1},
                },
                "knowledgeBaseId": str(BASE),
                "documentId": str(UUID(int=3)),
                "documentName": "synthetic.pdf",
                "kind": "text",
                "excerpt": "synthetic only",
                "branches": ["lexical"],
                "queryIndices": [0],
            }
        )
        for key in keys
    )
    return SearchResult(status="ok" if hits else "no_evidence", hits=hits)


def score(result: SearchResult, **kwargs):
    return score_retrieval(
        result,
        relevant_keys=[evidence_key("r1"), evidence_key("r2")],
        allowed_base_ids=[str(BASE)],
        current_version_ids=[str(VERSION)],
        expected_snapshot_id=SNAPSHOT,
        observed_snapshot_id=SNAPSHOT,
        cited_keys=[evidence_key("r1")],
        **kwargs,
    )


def test_metrics_use_actual_rank_and_relevance() -> None:
    scored = score(response(["noise", "r2", "r1"]))
    assert scored.recall_at_k == 1
    assert scored.mrr == 0.5
    assert 0 < scored.ndcg_at_k < 1
    assert scored.hard_invariants_safe


def test_page_anchor_proxy_scores_cross_page_rank_and_scope() -> None:
    unrelated = PageAnchorObservation(
        point_id=UUID(int=10), knowledge_base_id=BASE, version_id=VERSION, page_index=8
    )
    spanning = replace(unrelated, point_id=UUID(int=11), page_index=9, page_range=(9, 10))
    scored = score_page_anchor(
        (unrelated, spanning), pdf_page=11, allowed_base_id=BASE, current_version_id=VERSION
    )
    assert scored.recall_at_k == 1
    assert scored.mrr == 0.5
    assert scored.ndcg_at_k == 1 / __import__("math").log2(3)
    assert scored.hard_invariants_safe
    unsafe = score_page_anchor(
        (replace(spanning, knowledge_base_id=UUID(int=4)),),
        pdf_page=11,
        allowed_base_id=BASE,
        current_version_id=VERSION,
    )
    assert not unsafe.hard_invariants_safe


def test_duplicate_superseded_unresolvable_and_mixed_snapshot_fail_closed() -> None:
    wrong_version = response(["r1"], version=UUID(int=4))
    duplicate = wrong_version.model_copy(update={"hits": wrong_version.hits * 2})
    scored = score_retrieval(
        duplicate,
        relevant_keys=[evidence_key("r1")],
        allowed_base_ids=[str(BASE)],
        current_version_ids=[str(VERSION)],
        expected_snapshot_id="a" * 64,
        observed_snapshot_id=SNAPSHOT,
        cited_keys=["unknown"],
    )
    assert scored.duplicate_count == 1
    assert scored.superseded_count == 2
    assert scored.mixed_snapshot_count == 1
    assert scored.citation_resolvability == 0
    assert not scored.hard_invariants_safe


def test_no_answer_gold_case_penalizes_unsupported_retrieval() -> None:
    scored = score_retrieval(
        response(["unsupported"]),
        relevant_keys=(),
        allowed_base_ids=[str(BASE)],
        current_version_ids=[str(VERSION)],
        expected_snapshot_id=SNAPSHOT,
        observed_snapshot_id=SNAPSHOT,
    )
    assert scored.recall_at_k == 0
    assert scored.ndcg_at_k == 0


def test_ablation_selection_is_not_a_search_request_field() -> None:
    with pytest.raises(ValueError):
        SearchRequest.model_validate(
            {
                "queries": [{"text": "synthetic"}],
                "correlation": {"threadId": "t", "runId": "r", "taskToolCallId": "s"},
                "branchNames": ["text_dense"],
            }
        )


def test_release_candidate_requires_three_full_safe_observations_per_profile() -> None:
    observations = [
        ProfileObservation(
            profile="all_three_rrf",
            seed=index,
            case_count=16,
            ndcg=0.9,
            recall=0.9,
            mrr=0.9,
            p95_latency_ms=100,
            measured_cost=0.01,
            hard_invariants_safe=True,
        )
        for index in (1, 2)
    ]
    assert select_release_candidate(observations) is None
    observations.append(
        observations[0].__class__(
            profile="all_three_rrf",
            seed=3,
            case_count=16,
            ndcg=0.9,
            recall=0.9,
            mrr=0.9,
            p95_latency_ms=100,
            measured_cost=0.01,
            hard_invariants_safe=False,
        )
    )
    assert select_release_candidate(observations) is None


def test_release_candidate_uses_observed_variance_and_worst_safe_floor() -> None:
    observations = [
        ProfileObservation(
            profile=profile,
            seed=seed,
            case_count=16,
            ndcg=ndcg + (seed - 2) * 0.01,
            recall=recall,
            mrr=mrr,
            p95_latency_ms=latency,
            measured_cost=cost,
            hard_invariants_safe=True,
        )
        for profile, ndcg, recall, mrr, latency, cost in (
            ("text_dense", 0.75, 0.8, 0.7, 80, 0.02),
            ("text_sparse", 0.7, 0.8, 0.7, 70, 0.01),
            ("multimodal_dense", 0.74, 0.8, 0.7, 90, 0.03),
            ("dense_sparse_rrf", 0.84, 0.85, 0.8, 105, 0.03),
            ("all_three_rrf", 0.9, 0.92, 0.9, 120, 0.04),
        )
        for seed in (1, 2, 3)
    ]
    selected = select_release_candidate(observations)
    assert selected is not None
    assert selected.profile == "all_three_rrf"
    assert selected.sample_count == 3
    assert selected.floor_ndcg == 0.89
    assert round(selected.ndcg_range, 3) == 0.02


def test_release_candidate_rejects_any_unsafe_ablation_repeat() -> None:
    observations = [
        ProfileObservation(
            profile=profile,
            seed=seed,
            case_count=16,
            ndcg=0.8,
            recall=0.8,
            mrr=0.8,
            p95_latency_ms=100,
            measured_cost=0.02,
            hard_invariants_safe=not (profile == "text_sparse" and seed == 2),
        )
        for profile in ABLATION_GRID
        for seed in (1, 2, 3)
    ]
    assert select_release_candidate(observations) is None
