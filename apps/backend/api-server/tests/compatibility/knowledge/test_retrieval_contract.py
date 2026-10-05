"""Pinned Qdrant client contracts required by the retrieval phase."""

from qdrant_client import models


def test_four_request_hybrid_batch_preserves_exact_scope() -> None:
    scope = models.Filter(
        must=[
            models.FieldCondition(
                key="knowledge_base_id", match=models.MatchValue(value="synthetic-base")
            ),
            models.FieldCondition(
                key="version_id", match=models.MatchValue(value="synthetic-version")
            ),
        ]
    )
    sparse_params = models.SearchParams(idf=models.IdfCorpusParams(corpus=scope))
    branches = [
        models.Prefetch(query=[0.1, 0.2], using="text_dense", filter=scope, limit=8),
        models.Prefetch(
            query=models.SparseVector(indices=[1], values=[0.5]),
            using="text_sparse",
            filter=scope,
            params=sparse_params,
            limit=8,
        ),
        models.Prefetch(query=[0.3, 0.4], using="multimodal_dense", filter=scope, limit=8),
    ]
    batch = [
        models.QueryRequest(
            prefetch=branches,
            query=models.RrfQuery(rrf=models.Rrf()),
            filter=scope,
            limit=5,
        ),
        *[
            models.QueryRequest(
                query=branch.query,
                using=branch.using,
                filter=scope,
                params=branch.params,
                limit=branch.limit,
            )
            for branch in branches
        ],
    ]

    assert len(batch) == 4
    assert isinstance(batch[0].query, models.RrfQuery)
    assert all(request.filter is scope for request in batch)
    assert all(prefetch.filter is scope for prefetch in batch[0].prefetch)
    assert branches[1].params.idf.corpus is scope
    assert batch[2].params.idf.corpus is scope
