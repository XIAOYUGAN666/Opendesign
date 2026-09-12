from __future__ import annotations

import os
from uuid import NAMESPACE_URL, uuid4, uuid5

import pytest

pytestmark = [pytest.mark.compatibility, pytest.mark.qdrant_live]

if os.getenv("RUN_KNOWLEDGE_QDRANT_LIVE") != "1":
    pytest.skip("set RUN_KNOWLEDGE_QDRANT_LIVE=1", allow_module_level=True)

from tests.compatibility.knowledge.conftest import safe_probe


def test_named_vectors_tenant_indexes_idempotent_scoped_read_and_delete(qdrant_collection):
    __tracebackhide__ = True
    with safe_probe("Qdrant named vectors and tenant scope"):
        from qdrant_client import models

        client, collection = qdrant_collection
        tenant_a, tenant_b, document, version = [str(uuid4()) for _ in range(4)]
        info = client.get_collection(collection)
        assert info.config.params.vectors["text_dense"].size == 1536
        assert info.config.params.vectors["multimodal_dense"].size == 768
        assert info.config.params.sparse_vectors["text_sparse"].modifier == models.Modifier.IDF
        assert info.payload_schema["knowledge_base_id"].params.is_tenant is True
        assert set(info.payload_schema) == {
            "knowledge_base_id",
            "document_id",
            "version_id",
            "point_kind",
            "page_index",
        }

        def scope(tenant):
            return models.Filter(
                must=[
                    models.FieldCondition(
                        key="knowledge_base_id", match=models.MatchValue(value=tenant)
                    )
                ]
            )

        points = []
        for ordinal, tenant in enumerate([tenant_a, tenant_b]):
            points.append(
                models.PointStruct(
                    id=str(uuid5(NAMESPACE_URL, f"{version}/{ordinal}/0/text_chunk")),
                    vector={
                        "text_dense": [1.0] + [0.0] * 1535,
                        "text_sparse": models.SparseVector(indices=[7], values=[1.0]),
                    },
                    payload={
                        "knowledge_base_id": tenant,
                        "document_id": document,
                        "version_id": version,
                        "point_kind": "text_chunk",
                        "page_index": ordinal,
                    },
                )
            )
        for _ in range(2):
            assert (
                client.upsert(collection, points, wait=True).status == models.UpdateStatus.COMPLETED
            )
        assert client.count(collection, count_filter=scope(tenant_a), exact=True).count == 1
        rows, _ = client.scroll(collection, scroll_filter=scope(tenant_a), with_vectors=True)
        assert len(rows) == 1 and rows[0].id == points[0].id
        assert set(rows[0].vector) == {"text_dense", "text_sparse"}
        result = client.query_points(
            collection,
            query=models.SparseVector(indices=[7], values=[1.0]),
            using="text_sparse",
            query_filter=scope(tenant_a),
            search_params=models.SearchParams(idf=models.IdfCorpusParams(corpus=scope(tenant_a))),
        )
        assert len(result.points) == 1
        import math

        assert result.points[0].score == pytest.approx(math.log(1 + 0.5 / 1.5), rel=1e-5)
        deletion = models.FilterSelector(
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="knowledge_base_id", match=models.MatchValue(value=tenant_a)
                    ),
                    models.FieldCondition(
                        key="document_id", match=models.MatchValue(value=document)
                    ),
                ]
            )
        )
        assert (
            client.delete(collection, deletion, wait=True).status == models.UpdateStatus.COMPLETED
        )
        assert client.count(collection, count_filter=scope(tenant_a), exact=True).count == 0
        assert client.count(collection, count_filter=scope(tenant_b), exact=True).count == 1


def test_bounded_parallel_batches_preserve_multimodal_slots(qdrant_collection, record_property):
    __tracebackhide__ = True
    with safe_probe("Qdrant bounded parallel batches"):
        import json
        from concurrent.futures import ThreadPoolExecutor

        from qdrant_client import models

        client, collection = qdrant_collection
        tenant, document, version = [str(uuid4()) for _ in range(3)]
        points = [
            models.PointStruct(
                id=str(uuid5(NAMESPACE_URL, f"{version}/{index}/0/image")),
                vector={"multimodal_dense": [1.0] + [0.0] * 767},
                payload={
                    "knowledge_base_id": tenant,
                    "document_id": document,
                    "version_id": version,
                    "point_kind": "image",
                    "page_index": index,
                    "synthetic_text": "x" * 65_536,
                },
            )
            for index in range(128)
        ]
        batches = [points[:64], points[64:]]
        encoded_sizes = [
            len(
                json.dumps(
                    {"points": [point.model_dump(exclude_none=True) for point in batch]},
                    separators=(",", ":"),
                ).encode()
            )
            for batch in batches
        ]
        record_property("tested_text_leaf_bytes", 65_536)
        record_property("tested_batch_points", 64)
        record_property("tested_parallel_streams", 2)
        record_property("estimated_max_request_json_bytes", max(encoded_sizes))
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(
                pool.map(lambda batch: client.upsert(collection, batch, wait=True), batches)
            )
        assert all(result.status == models.UpdateStatus.COMPLETED for result in results)
        scope = models.Filter(
            must=[
                models.FieldCondition(
                    key="knowledge_base_id", match=models.MatchValue(value=tenant)
                ),
                models.FieldCondition(key="version_id", match=models.MatchValue(value=version)),
            ]
        )
        assert client.count(collection, count_filter=scope, exact=True).count == 128
        rows, offset = client.scroll(collection, scroll_filter=scope, limit=256, with_vectors=True)
        assert offset is None and {row.id for row in rows} == {point.id for point in points}
        assert all(set(row.vector) == {"multimodal_dense"} for row in rows)
        assert all(len(row.vector["multimodal_dense"]) == 768 for row in rows)
        assert all(row.payload["synthetic_text"] == "x" * 65_536 for row in rows)
        client.delete(collection, models.FilterSelector(filter=scope), wait=True)
        assert client.count(collection, count_filter=scope, exact=True).count == 0


def test_configured_http_body_boundary_and_single_point_envelope(
    qdrant_collection, record_property
):
    __tracebackhide__ = True
    with safe_probe("Qdrant configured HTTP request boundary"):
        import json

        import httpx

        client, collection = qdrant_collection
        # Explicit operator assertion, not a guessed/default server limit. Bounded
        # so this diagnostic cannot allocate an arbitrarily large request body.
        limit = int(os.environ["KNOWLEDGE_TEST_QDRANT_REQUEST_BYTES"])
        assert 1024 * 1024 <= limit <= 32 * 1024 * 1024
        point_id = str(uuid4())
        point = {
            "id": point_id,
            "vector": {
                "text_dense": [1.0] + [0.0] * 1535,
                "multimodal_dense": [1.0] + [0.0] * 767,
                "text_sparse": {"indices": [7], "values": [1.0]},
            },
            "payload": {
                "knowledge_base_id": str(uuid4()),
                "document_id": str(uuid4()),
                "version_id": str(uuid4()),
                "point_kind": "image",
                "page_index": 0,
                "synthetic_text": "",
            },
        }

        def encode(value):
            return json.dumps(value, separators=(",", ":")).encode("utf-8")

        point["payload"]["synthetic_text"] = "x" * (131_072 - len(encode(point)))
        assert len(encode(point)) == 131_072
        body = encode({"points": [point]})
        url = os.environ.get("QDRANT_URL", "http://127.0.0.1:6333").rstrip("/")
        headers = {"Content-Type": "application/json"}
        if os.environ.get("QDRANT_API_KEY"):
            headers["api-key"] = os.environ["QDRANT_API_KEY"]
        endpoint = f"{url}/collections/{collection}/points?wait=true"
        with httpx.Client(timeout=30, trust_env=False, headers=headers) as transport:
            response = transport.put(endpoint, content=body)
            assert response.status_code == 200
            assert response.json()["result"]["status"] == "completed"
            record_property("accepted_single_point_json_bytes", len(encode(point)))
            # Legal JSON trailing whitespace isolates HTTP body size from point
            # payload limits; no giant payload is retained by the vector store.
            at_limit = body + b" " * (limit - len(body))
            response = transport.put(endpoint, content=at_limit)
            record_property("at_limit_status", response.status_code)
            assert response.status_code == 200
            assert response.json()["result"]["status"] == "completed"
            response = transport.put(endpoint, content=at_limit + b" ")
            record_property("over_limit_status", response.status_code)
            assert response.status_code in {400, 413}
        record_property("configured_request_bytes", limit)
        rows = client.retrieve(collection, [point_id], with_vectors=True)
        assert len(rows) == 1 and rows[0].payload == point["payload"]
        assert set(rows[0].vector) == set(point["vector"])
        assert client.count(collection, exact=True).count == 1
