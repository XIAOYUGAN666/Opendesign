import hashlib
from uuid import uuid4

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import update

from src.infrastructure.app_factory import create_app
from src.modules.knowledge.models import KnowledgeDocument
from src.modules.knowledge.retrieval.contracts import PageLocation
from tests.integration.knowledge.test_actual_revisions import ingested
from tests.integration.knowledge.test_canonical_catalog import config, run
from tests.integration.knowledge.test_generation_coordinator import (
    candidate,
    fixture,
    publish,
    ready,
)
from tests.integration.knowledge.test_knowledge_catalog_api import _settings
from tests.integration.knowledge.test_knowledge_deletion import deletion_setup
from tests.unit.modules.knowledge.test_canonical_representation import body

PREFIX = "/api/internal/v1/knowledge/research-contexts"
AGENT_HEADERS = {"Authorization": "Bearer agent-token-for-integration-tests"}
CORRELATION = {"threadId": "thread-read", "runId": "run-read", "taskToolCallId": "task-read"}


def test_exact_page_skips_embedding_and_rechecks_current_visibility(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def seed():
        engine, factory, store, _, _, coordinator = await fixture(postgres_url, tmp_path)
        try:
            job, canonical = await candidate(factory, store, text="证据原文")
            await publish(factory, store, job, await ready(coordinator, job, canonical))
            return job, factory
        finally:
            await engine.dispose()

    job, factory = run(seed())
    app = create_app(_settings(postgres_url, tmp_path))
    scope = {"kind": "selected", "knowledgeBaseIds": [str(job.knowledge_base_id)]}
    with TestClient(app) as client:
        opened = client.post(
            PREFIX, headers=AGENT_HEADERS, json={"scope": scope, "correlation": CORRELATION}
        )
        assert opened.status_code == 201
        path = f"{PREFIX}/{opened.json()['id']}"
        location = {"kind": "page", "physicalPage": 1}
        request = {
            "correlation": CORRELATION,
            "targets": [
                {"kind": "location", "documentId": str(job.document_id), "location": location},
                {"kind": "location", "documentId": str(uuid4()), "location": location},
            ],
        }
        assert client.post(f"{path}/read", json=request).status_code == 401
        read = client.post(f"{path}/read", json=request, headers=AGENT_HEADERS)
        assert read.status_code == 200, read.json()
        first, unknown = read.json()["items"]
        assert first["status"] == "ok" and first["blocks"][0]["text"] == "证据原文"
        assert unknown["status"] == "unavailable"
        assert "original provider object" not in read.text
        count = client.post(
            f"{path}/browse",
            headers=AGENT_HEADERS,
            json={"correlation": CORRELATION, "kind": "count", "documentId": str(job.document_id)},
        ).json()
        assert count["observedCount"] == 1 and count["countUnit"] == "canonical_evidence"

        async def disable():
            try:
                async with factory.begin() as session:
                    await session.execute(
                        update(KnowledgeDocument)
                        .where(KnowledgeDocument.id == job.document_id)
                        .values(enabled=False, revision=KnowledgeDocument.revision + 1)
                    )
            finally:
                await factory.kw["bind"].dispose()

        run(disable())
        response = client.post(f"{path}/read", json=request, headers=AGENT_HEADERS)
        assert response.status_code == 409
        assert response.json()["error"]["details"]["code"] == "research_context_stale"


def test_long_table_cursor_no_gap_or_duplicate(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")
    rows = [[f"{index:03}", "  original spaces  "] for index in range(117)]

    async def seed():
        engine, factory, store, _, _, coordinator = await fixture(postgres_url, tmp_path)
        try:
            source = body()
            template = source.model_copy(
                update={
                    "block": source.block.model_copy(update={"structure": ({"rows": rows},)}),
                    "declared_locations": (PageLocation(kind="page", physical_page=2),),
                }
            )
            job, canonical = await candidate(factory, store, template=template)
            await publish(factory, store, job, await ready(coordinator, job, canonical))
            return job.document_id, canonical.id, source.block.block_id
        finally:
            await engine.dispose()

    document_id, canonical_id, block_id = run(seed())
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        opened = client.post(
            PREFIX,
            headers=AGENT_HEADERS,
            json={"scope": {"kind": "all_active_global"}, "correlation": CORRELATION},
        )
        assert opened.status_code == 201
        reads = client.post(
            f"{PREFIX}/{opened.json()['id']}/read",
            headers=AGENT_HEADERS,
            json={
                "correlation": CORRELATION,
                "targets": [
                    {
                        "kind": "location",
                        "documentId": str(document_id),
                        "blockKind": kind,
                        "location": {"kind": "page", "physicalPage": 2},
                    }
                    for kind in ("text", "table")
                ],
            },
        )
        assert reads.status_code == 200, reads.json()
        text, table = reads.json()["items"]
        assert not text["blocks"]
        assert table["blocks"][0]["locator"]["blockId"] == str(block_id)
        assert table["blocks"][0]["declaredLocations"][0]["physicalPage"] == 2
        path = f"{PREFIX}/{opened.json()['id']}/browse"
        query = {
            "correlation": CORRELATION,
            "kind": "table_rows",
            "pageSize": 27,
            "table": {
                "canonicalRevisionId": str(canonical_id),
                "blockId": str(block_id),
                "location": {"kind": "page", "physicalPage": 1},
            },
        }
        observed = []
        for _ in range(5):
            response = client.post(path, headers=AGENT_HEADERS, json=query)
            assert response.status_code == 200, response.json()
            page = response.json()
            observed.extend((entry["rowNumber"], entry["cells"]) for entry in page["entries"])
            if page["exhausted"]:
                assert page["nextCursor"] is None
                break
            query["cursor"] = page["nextCursor"]
            assert query["cursor"]
            assert (
                client.post(path, headers=AGENT_HEADERS, json={**query, "pageSize": 26}).status_code
                == 422
            )
        assert observed == list(enumerate(rows, 1))


def test_knowledge_image_query_rejects_other_thread_attachment(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")
    correlation = {**CORRELATION, "threadId": str(uuid4())}
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        opened = client.post(
            PREFIX,
            headers=AGENT_HEADERS,
            json={"scope": {"kind": "all_active_global"}, "correlation": correlation},
        )
        assert opened.status_code == 201
        path = f"{PREFIX}/{opened.json()['id']}/search"
        query = {"correlation": correlation, "queries": [{"text": "找图"}]}
        unavailable = client.post(path, headers=AGENT_HEADERS, json=query)
        assert unavailable.status_code == 503
        assert unavailable.json()["error"]["details"]["code"] == "retrieval_unavailable"
        query["image"] = {
            "attachmentId": str(uuid4()),
            "scope": {
                "threadId": str(uuid4()),
                "workspaceId": str(uuid4()),
                "workspaceBindingVersion": 1,
            },
        }
        denied = client.post(path, headers=AGENT_HEADERS, json=query)
        assert denied.json()["error"]["details"]["code"] == "invalid_visual_asset"


def test_visual_receipt_returns_verified_png_and_rejects_changed_hash(postgres_url, tmp_path):
    command.upgrade(config(postgres_url), "head")

    async def seed():
        parts, _, _ = await deletion_setup(postgres_url, tmp_path)
        try:
            job, _, _ = await ingested(parts, tmp_path, page_label="附录甲")
            return job.document_id
        finally:
            await parts[0].dispose()

    document_id = run(seed())
    with TestClient(create_app(_settings(postgres_url, tmp_path))) as client:
        opened = client.post(
            PREFIX,
            headers=AGENT_HEADERS,
            json={"scope": {"kind": "all_active_global"}, "correlation": CORRELATION},
        )
        assert opened.status_code == 201
        path = f"{PREFIX}/{opened.json()['id']}"
        read = client.post(
            f"{path}/read",
            headers=AGENT_HEADERS,
            json={
                "correlation": CORRELATION,
                "includeVisual": True,
                "targets": [
                    {
                        "kind": "location",
                        "documentId": str(document_id),
                        "location": {"kind": "page", "physicalPage": 1},
                    }
                ],
            },
        )
        assert read.status_code == 200, read.json()
        reference = read.json()["items"][0]["visuals"][0]
        printed_label = reference["location"].get("printedLabel")
        assert printed_label == "附录甲"
        printed = client.post(
            f"{path}/read",
            headers=AGENT_HEADERS,
            json={
                "correlation": CORRELATION,
                "targets": [
                    {"kind": "printed_page", "documentId": str(document_id), "label": printed_label}
                ],
            },
        )
        assert printed.status_code == 200
        assert printed.json()["items"][0]["blocks"][0]["locator"]["location"]["physicalPage"] == 1
        response = client.post(
            f"{path}/visual",
            headers=AGENT_HEADERS,
            json={"correlation": CORRELATION, "visual": reference},
        )
        assert response.status_code == 200 and response.headers["content-type"] == "image/png"
        assert response.headers["cache-control"] == "no-store"
        assert hashlib.sha256(response.content).hexdigest() == reference["sha256"]
        reference["sha256"] = "0" * 64
        denied = client.post(
            f"{path}/visual",
            headers=AGENT_HEADERS,
            json={"correlation": CORRELATION, "visual": reference},
        )
        assert denied.json()["error"]["details"]["code"] == "invalid_visual_asset"
