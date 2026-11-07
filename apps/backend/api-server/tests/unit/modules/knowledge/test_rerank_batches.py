from uuid import UUID

from src.modules.knowledge.retrieval.ranking import Candidate, RankingLane, rank_candidates


def _candidate(number, query_index=0):
    return Candidate(
        canonical_id=UUID(int=100), block_id=UUID(int=number), query_indices=(query_index,)
    )


def test_multibase_scores_fused_by_rank():
    a, b, c = (_candidate(number) for number in range(1, 4))
    lanes = (
        RankingLane((a.identity, b.identity)),
        RankingLane((b.identity, c.identity)),
    )
    assert rank_candidates((a, b, c), lanes, limit=3) == (b, a, c)


def test_rerank_batch_order_preserves_candidates_and_requirement_coverage():
    a, b, c = _candidate(1), _candidate(2), _candidate(3, query_index=1)
    lanes = (
        RankingLane((a.identity, b.identity)),
        RankingLane((b.identity, a.identity), weight=2),
        RankingLane((c.identity,)),
    )
    assert rank_candidates((a, b, c), lanes, limit=2) == (b, c)
    assert set(rank_candidates((a, b, c), lanes, limit=3)) == {a, b, c}
