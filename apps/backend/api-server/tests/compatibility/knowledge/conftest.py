from __future__ import annotations

import os
import warnings
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

import pytest


@contextmanager
def safe_probe(name: str) -> Iterator[None]:
    """Suppress vendor exception chains and warnings at the probe boundary."""
    __tracebackhide__ = True
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            yield
    except Exception as error:  # noqa: BLE001 -- third-party messages may contain private data.
        # contextlib is also handling the original exception; explicitly suppress it.
        raise pytest.fail.Exception(
            f"{name} contract failed ({type(error).__name__}); inspect privately before enabling ingestion",
            pytrace=False,
        ) from None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if item.get_closest_marker("provider_live") or item.get_closest_marker("qdrant_live"):
        # Includes output written to OS descriptors or vendor-installed log handlers.
        report.sections.clear()


@pytest.fixture
def require_secret() -> Callable[[str], str]:
    def require(name: str) -> str:
        __tracebackhide__ = True
        value = os.environ.get(name, "").strip()
        if not value:
            pytest.fail(f"live probe requires {name} in the process environment", pytrace=False)
        return value

    return require


@pytest.fixture
def mineru_client(require_secret: Callable[[str], str]) -> Iterator[Any]:
    __tracebackhide__ = True
    token = require_secret("MINERU_TOKEN")
    with safe_probe("MinerU client"):
        from tests.compatibility.knowledge.precision_probe import PrecisionProbe

        client = PrecisionProbe(token)
        try:
            yield client
        finally:
            client.close()


@pytest.fixture
def qdrant_collection() -> Iterator[tuple[Any, str]]:
    __tracebackhide__ = True
    url = os.environ.get("QDRANT_URL", "http://127.0.0.1:6333")
    parsed = urlsplit(url)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        pytest.fail("Qdrant compatibility probes require a loopback HTTP origin", pytrace=False)
    collection = f"knowledge_test_{uuid4().hex}"
    with safe_probe("Qdrant collection lifecycle"):
        from qdrant_client import QdrantClient, models

        client = QdrantClient(
            url=url,
            api_key=os.environ.get("QDRANT_API_KEY") or None,
            timeout=20,
            check_compatibility=True,
        )
        created = False
        try:
            assert client.info().version == "1.19.1", "operator version must match the plan"
            assert not client.collection_exists(collection)
            created = client.create_collection(
                collection_name=collection,
                vectors_config={
                    "text_dense": models.VectorParams(size=1536, distance=models.Distance.COSINE),
                    "multimodal_dense": models.VectorParams(
                        size=768, distance=models.Distance.COSINE
                    ),
                },
                sparse_vectors_config={
                    "text_sparse": models.SparseVectorParams(modifier=models.Modifier.IDF)
                },
                shard_number=1,
            )
            assert created
            for field, schema in {
                "knowledge_base_id": models.KeywordIndexParams(type="keyword", is_tenant=True),
                "document_id": models.PayloadSchemaType.UUID,
                "version_id": models.PayloadSchemaType.UUID,
                "point_kind": models.PayloadSchemaType.KEYWORD,
                "page_index": models.PayloadSchemaType.INTEGER,
            }.items():
                client.create_payload_index(collection, field, field_schema=schema, wait=True)
            yield client, collection
        finally:
            try:
                if created:
                    assert client.delete_collection(collection)
                    assert not client.collection_exists(collection)
            finally:
                client.close()
