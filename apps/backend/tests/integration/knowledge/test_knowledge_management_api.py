from __future__ import annotations

import time
from contextlib import contextmanager
from uuid import uuid4

from alembic import command
from fastapi.testclient import TestClient

from src.interfaces.api.app_factory import create_app
from tests.integration.knowledge.test_default_ingestion_pipeline import _integrations, _pdf
from tests.integration.knowledge.test_knowledge_catalog_api import HEADERS, _config, _settings
from tests.integration.knowledge.test_local_file_ingestion_api import TAURI_HEADERS


@contextmanager
def published_client(postgres_url, tmp_path, integrations=None, source=None, *, timeout_seconds=10):
    command.upgrade(_config(postgres_url), "head")
    data = tmp_path / "data"
    data.mkdir()
    settings = _settings(postgres_url, data).model_copy(
        update={
            "mineru_token": "configured",
            "dashscope_api_key": "configured",
        }
    )
    bundle = integrations or _integrations()
    app = create_app(settings, knowledge_integration_factory=lambda _settings, _store: bundle)
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Management"}
        ).json()
        job = client.post(
            f"/api/internal/v1/knowledge-bases/{base['id']}/document-intakes",
            headers=TAURI_HEADERS,
            json={
                "idempotencyKey": str(uuid4()),
                "files": [
                    {"ordinal": 0, "selectedPath": str(source or _pdf(tmp_path / "sample.pdf"))}
                ],
            },
        ).json()[0]
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            status = client.get(f"/api/v1/knowledge-ingestions/{job['id']}", headers=HEADERS).json()
            if status["stage"] in {"published", "terminal_failed"}:
                break
            time.sleep(0.01)
        assert status["stage"] == "published", status
        yield client, base["id"], job["documentId"], bundle


def wait_operation(client, operation_id):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/knowledge-operations/{operation_id}", headers=HEADERS)
        assert response.status_code == 200
        result = response.json()
        if result["state"] not in {"queued", "running"}:
            return result
        time.sleep(0.01)
    raise AssertionError("operation did not settle")


def test_unpublished_document_can_be_renamed_but_cannot_be_enabled(postgres_url, tmp_path):
    from sqlalchemy import create_engine, text

    command.upgrade(_config(postgres_url), "head")
    app = create_app(_settings(postgres_url, tmp_path))
    with TestClient(app) as client:
        base = client.post(
            "/api/v1/knowledge-bases", headers=HEADERS, json={"name": "Pending"}
        ).json()["id"]
        document = str(uuid4())
        engine = create_engine(postgres_url)
        try:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "INSERT INTO knowledge_documents "
                        "(id,knowledge_base_id,source_kind,source_identity_sha256,display_name,state) "
                        "VALUES (:id,:base,'local_file',:sha,'pending.pdf','processing')"
                    ),
                    {"id": document, "base": base, "sha": "a" * 64},
                )
        finally:
            engine.dispose()
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        before = client.get(path, headers=HEADERS).json()
        assert before["currentVersionId"] is None
        result = client.patch(
            path,
            headers={**HEADERS, "Idempotency-Key": str(uuid4())},
            json={"expectedRevision": before["revision"], "displayName": "processing.pdf"},
        )
        assert result.status_code == 200
        assert (
            client.patch(
                path,
                headers={**HEADERS, "Idempotency-Key": str(uuid4())},
                json={"expectedRevision": result.json()["revision"], "enabled": True},
            ).status_code
            == 409
        )


def test_same_name_upload_does_not_replace_processing_info(postgres_url, tmp_path):
    with published_client(postgres_url, tmp_path) as (client, base, document, _):
        uploaded = client.post(
            f"/api/internal/v1/knowledge-bases/{base}/document-intakes",
            headers=TAURI_HEADERS,
            json={
                "idempotencyKey": str(uuid4()),
                "files": [{"ordinal": 0, "selectedPath": str(tmp_path / "sample.pdf")}],
            },
        )
        assert uploaded.status_code == 200
        assert uploaded.json()[0]["documentId"] != document
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        assert client.get(path, headers=HEADERS).json()["latestIngestion"]["stage"] == "published"
        info = client.get(path + "/info", headers=HEADERS).json()
        assert info["document"]["latestIngestion"]["stage"] == "published" and info["logs"]


def test_document_metadata_revision_info_and_batch_are_authoritative(postgres_url, tmp_path):
    with published_client(postgres_url, tmp_path) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        before = client.get(path, headers=HEADERS).json()
        headers = {**HEADERS, "Idempotency-Key": str(uuid4())}
        body = {"expectedRevision": before["revision"], "displayName": "Renamed.pdf"}
        renamed = client.patch(path, headers=headers, json=body)
        assert renamed.status_code == 200
        assert renamed.json()["createdAt"] == before["createdAt"]
        assert renamed.json()["revision"] == before["revision"] + 1
        assert client.patch(path, headers=headers, json=body).json() == renamed.json()
        assert (
            client.patch(
                path, headers={**HEADERS, "Idempotency-Key": str(uuid4())}, json=body
            ).status_code
            == 409
        )
        info = client.get(path + "/info", headers=HEADERS)
        assert info.status_code == 200
        assert info.json()["document"]["chunkCount"] > 0
        assert info.json()["logs"]
        assert "creator" not in info.text.lower()
        response = client.post(
            f"/api/v1/knowledge-bases/{base}/document-batch-operations",
            headers={**HEADERS, "Idempotency-Key": str(uuid4())},
            json={
                "action": "disable",
                "targets": [
                    {"documentId": document, "expectedRevision": renamed.json()["revision"]}
                ],
            },
        )
        assert response.status_code == 202
        result = wait_operation(client, response.json()["operationId"])
        assert result["state"] == "applied"
        after = client.get(path, headers=HEADERS).json()
        assert after["enabled"] is False
        assert after["currentVersionId"] == before["currentVersionId"]


def test_idempotent_chunk_create_returns_same_operation(postgres_url, tmp_path):
    with published_client(postgres_url, tmp_path) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        page = client.get(path + "/chunks", headers=HEADERS)
        assert page.status_code == 200
        before = page.json()
        key = str(uuid4())
        body = {
            "action": "create",
            "create": {
                "chunkId": str(uuid4()),
                "content": {"kind": "text_chunk", "text": "new verified content"},
            },
        }
        headers = {**HEADERS, "Idempotency-Key": key}
        first = client.post(path + "/chunk-mutations", headers=headers, json=body)
        assert first.status_code == 202
        second = client.post(path + "/chunk-mutations", headers=headers, json=body)
        assert (
            second.status_code == 202
            and first.json()["operationId"] == second.json()["operationId"]
        )
        result = wait_operation(client, first.json()["operationId"])
        assert result["state"] == "applied"
        after = client.get(path + "/chunks", headers=HEADERS).json()
        assert after["total"] == before["total"] + 1
        assert after["versionId"] != before["versionId"]
        body["create"]["content"]["text"] = "different"
        assert client.post(path + "/chunk-mutations", headers=headers, json=body).status_code == 409


def test_document_batch_reports_each_target_without_cross_target_rollback(postgres_url, tmp_path):
    with published_client(postgres_url, tmp_path) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        before = client.get(path, headers=HEADERS).json()
        missing = str(uuid4())
        response = client.post(
            f"/api/v1/knowledge-bases/{base}/document-batch-operations",
            headers={**HEADERS, "Idempotency-Key": str(uuid4())},
            json={
                "action": "disable",
                "targets": [
                    {"documentId": document, "expectedRevision": before["revision"]},
                    {"documentId": missing, "expectedRevision": 1},
                ],
            },
        )
        assert response.status_code == 202
        result = wait_operation(client, response.json()["operationId"])
        assert result["state"] == "partial"
        outcomes = {item["targetId"]: item["state"] for item in result["items"]}
        assert outcomes[document] == "applied" and outcomes[missing] == "conflict"
        assert (
            next(item for item in result["items"] if item["targetId"] == missing)["reason"]
            == "revision_conflict"
        )
        after = client.get(path, headers=HEADERS).json()
        assert after["enabled"] is False and after["revision"] == before["revision"] + 1


def test_chunk_facets_count_search_and_the_other_group(postgres_url, tmp_path):
    with published_client(postgres_url, tmp_path) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        for kind, enabled in (("code", False), ("text_chunk", True)):
            response = client.post(
                path + "/chunk-mutations",
                headers={**HEADERS, "Idempotency-Key": str(uuid4())},
                json={
                    "action": "create",
                    "create": {
                        "chunkId": str(uuid4()),
                        "enabled": enabled,
                        "content": {"kind": kind, "text": "facet needle"},
                    },
                },
            )
            assert wait_operation(client, response.json()["operationId"])["state"] == "applied"
        page = client.get(
            path + "/chunks",
            headers=HEADERS,
            params={"search": "facet needle", "pointKinds": "text_chunk", "enabled": "false"},
        ).json()
        assert page["filteredTotal"] == 0
        assert {f["value"]: f["count"] for f in page["facets"]["type"]} == {"code": 1}
        assert {f["value"]: f["count"] for f in page["facets"]["status"]} == {"enabled": 1}


def test_fatal_provider_contract_failure_never_publishes_or_reports_applied_items(
    postgres_url, tmp_path
):
    from dataclasses import replace

    class Failure(RuntimeError):
        pass

    class FailingText:
        def __init__(self, inner):
            self.inner = inner

        async def embed_text(self, inputs, *, query, guard=None):
            if any("failed edit" in (item.text or "") for item in inputs):
                raise Failure("private-provider-token=do-not-expose")
            return await self.inner.embed_text(inputs, query=query, guard=guard)

        async def embed_visual(self, inputs, *, query, guard=None):
            return await self.inner.embed_visual(inputs, query=query, guard=guard)

    bundle = _integrations()
    bundle = replace(bundle, embeddings=FailingText(bundle.embeddings))
    with published_client(postgres_url, tmp_path, bundle) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        before = client.get(path + "/chunks", headers=HEADERS).json()
        response = client.post(
            path + "/chunk-mutations",
            headers={**HEADERS, "Idempotency-Key": str(uuid4())},
            json={
                "action": "create",
                "create": {
                    "chunkId": str(uuid4()),
                    "content": {"kind": "text_chunk", "text": "failed edit"},
                },
            },
        )
        assert response.status_code == 202
        result = wait_operation(client, response.json()["operationId"])
        assert result["state"] == "failed"
        assert all(item["state"] == "failed" for item in result["items"])
        assert "private-provider-token" not in str(result)
        after = client.get(path + "/chunks", headers=HEADERS).json()
        assert after["versionId"] == before["versionId"] and after["total"] == before["total"]
