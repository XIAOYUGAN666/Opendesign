from __future__ import annotations

from uuid import uuid4

from tests.integration.knowledge.test_knowledge_catalog_api import HEADERS
from tests.integration.knowledge.test_knowledge_management_api import published_client


def test_published_catalog_backfills_projection_once(postgres_url, tmp_path, monkeypatch):
    from sqlalchemy import create_engine, text

    from src.modules.knowledge.representation.canonical import CanonicalReader

    opened = []
    read_body = CanonicalReader.read_body

    def record_body(self, record):
        opened.append(str(record.block_id))
        return read_body(self, record)

    with published_client(postgres_url, tmp_path) as (client, base, _document, _):
        path = f"/api/v1/knowledge-bases/{base}"
        monkeypatch.setattr(CanonicalReader, "read_body", record_body)
        detail = client.get(path, headers=HEADERS).json()
        assert detail["documents"][0]["chunkCount"] == 1
        assert opened == []
        version_id = detail["documents"][0]["currentVersionId"]

        engine = create_engine(postgres_url)
        try:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "DELETE FROM knowledge_canonical_browse WHERE canonical_revision_id = :id"
                    ),
                    {"id": version_id},
                )
            opened.clear()
            assert client.get(path, headers=HEADERS).json()["documents"][0]["chunkCount"] == 1
            assert len(opened) == 1
            opened.clear()
            assert client.get(path, headers=HEADERS).json()["documents"][0]["chunkCount"] == 1
            assert opened == []
        finally:
            engine.dispose()


def test_native_image_intake_is_private_scoped_and_publishes_actual_pixels(
    postgres_url, tmp_path, monkeypatch
):
    from dataclasses import replace

    from PIL import Image

    from src.modules.knowledge.revisions import KnowledgeRevisionPublisher
    from tests.integration.knowledge.test_default_ingestion_pipeline import (
        _Embeddings,
        _integrations,
    )

    errors = []
    original_fail = KnowledgeRevisionPublisher._fail

    async def capture_failure(self, operation_id, error):
        errors.append(error)
        await original_fail(self, operation_id, error)

    monkeypatch.setattr(KnowledgeRevisionPublisher, "_fail", capture_failure)
    from tests.integration.knowledge.test_knowledge_management_api import wait_operation
    from tests.integration.knowledge.test_local_file_ingestion_api import TAURI_HEADERS

    image = tmp_path / "real.png"
    Image.new("RGB", (17, 23), "red").save(image)

    class Visual(_Embeddings):
        async def embed_visual(self, inputs, *, query, guard=None):
            assert all(item.text is None and item.mime_type == "image/png" for item in inputs)
            return await super().embed_visual(inputs, query=query, guard=guard)

    bundle = replace(_integrations(), embeddings=Visual())
    with published_client(postgres_url, tmp_path, bundle) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        intake_path = f"/api/internal/v1/knowledge-bases/{base}/documents/{document}/image-intakes"
        body = {"idempotencyKey": str(uuid4()), "selectedPath": str(image)}
        assert client.post(intake_path, headers=HEADERS, json=body).status_code == 403
        intake = client.post(intake_path, headers=TAURI_HEADERS, json=body)
        assert intake.status_code == 200
        assert str(image) not in intake.text
        asset = intake.json()
        preview = client.get(
            path + f"/versions/{asset['intakeId']}/assets/{asset['assetId']}", headers=HEADERS
        )
        assert preview.status_code == 200
        mutation = client.post(
            path + "/chunk-mutations",
            headers={**HEADERS, "Idempotency-Key": str(uuid4())},
            json={
                "action": "create",
                "create": {
                    "chunkId": str(uuid4()),
                    "content": {"kind": "image", "assetIds": [asset["assetId"]]},
                },
            },
        )
        assert mutation.status_code == 202
        result = wait_operation(client, mutation.json()["operationId"])
        assert not errors
        assert result["state"] == "applied"
        download = client.get(
            path + f"/versions/{result['publishedVersionId']}/download", headers=HEADERS
        )
        assert download.status_code == 200 and download.json()["mediaType"] == "application/pdf"
        published_image = client.get(
            path + f"/versions/{result['publishedVersionId']}/assets/{asset['assetId']}",
            headers=HEADERS,
        )
        assert published_image.content == preview.content


def test_invalid_image_intake_leaves_no_receipt_or_artifact_and_can_retry(postgres_url, tmp_path):
    from PIL import Image

    from tests.integration.knowledge.test_local_file_ingestion_api import TAURI_HEADERS

    with published_client(postgres_url, tmp_path) as (client, base, document, _):
        path = f"/api/internal/v1/knowledge-bases/{base}/documents/{document}/image-intakes"
        source = tmp_path / "selected.png"
        source.write_bytes(b"not an image")
        body = {"idempotencyKey": str(uuid4()), "selectedPath": str(source)}
        response = client.post(path, headers=TAURI_HEADERS, json=body)
        assert response.status_code == 422 and str(source) not in response.text
        root = tmp_path / "data" / "knowledge" / "artifacts" / base / document
        assert not list(root.glob("*/derived/manual/*/image.png"))
        Image.new("RGB", (4, 4), "blue").save(source)
        assert client.post(path, headers=TAURI_HEADERS, json=body).status_code == 200


def test_asset_range_is_exact_and_scoped(postgres_url, tmp_path, monkeypatch):
    from src.modules.knowledge.artifacts.store import ArtifactStore
    from src.modules.knowledge.representation.canonical import CanonicalReader

    def unexpected_check(*_args):
        raise AssertionError("opening the original PDF should only use its stored reference")

    with published_client(postgres_url, tmp_path) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        page = client.get(path + "/chunks", headers=HEADERS).json()
        monkeypatch.setattr(ArtifactStore, "open_verified", unexpected_check)
        monkeypatch.setattr(CanonicalReader, "load_read_manifest", unexpected_check)
        preview = client.get(path + f"/previews/{page['versionId']}", headers=HEADERS)
        assert preview.status_code == 200
        assert preview.json()["status"] == "ready" and preview.json()["pageCount"] == 1
        asset = f"/versions/{page['versionId']}/assets/{preview.json()['assetId']}"
        source = client.get(path + asset, headers=HEADERS)
        assert source.status_code == 200 and source.content.startswith(b"%PDF-")
        response = client.get(path + asset, headers={**HEADERS, "Range": "bytes=0-4"})
        assert response.status_code == 206 and response.content == source.content[:5]
        assert response.headers["Content-Range"] == f"bytes 0-4/{len(source.content)}"
        assert (
            client.get(path + asset, headers={**HEADERS, "Range": "bytes=999999999-"}).status_code
            == 416
        )
        assert (
            client.get(path.replace(document, str(uuid4())) + asset, headers=HEADERS).status_code
            == 404
        )
        assert (
            client.get(path.replace(base, str(uuid4())) + asset, headers=HEADERS).status_code == 404
        )


def test_preview_covers_unselected_pages(postgres_url, tmp_path):
    from pypdf import PdfWriter

    source = tmp_path / "whole.pdf"
    writer = PdfWriter()
    for _ in range(3):
        writer.add_blank_page(width=100, height=100)
    with source.open("wb") as stream:
        writer.write(stream)
    with published_client(postgres_url, tmp_path, source=source) as (client, base, document, _):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        page = client.get(
            path + "/chunks", headers=HEADERS, params={"search": "no matching chunk"}
        ).json()
        assert page["filteredTotal"] == 0
        preview = client.get(path + f"/previews/{page['versionId']}", headers=HEADERS).json()
        assert preview["status"] == "ready" and preview["pageCount"] == 3


def test_large_page_uses_scoped_content_assets(postgres_url, tmp_path, monkeypatch):
    import json
    import zipfile
    from dataclasses import replace

    from src.modules.knowledge.integrations.mineru import MinerUArtifactSet
    from src.modules.knowledge.representation.canonical import CanonicalReader
    from tests.integration.knowledge.test_default_ingestion_pipeline import (
        _integrations,
        _SuccessfulMinerU,
    )

    body = "<table><tr><td>" + "content " * 10000 + "</td></tr></table>"

    class LargeTables(_SuccessfulMinerU):
        async def save_all(self, submission, destination, *, status=None):
            self.saves += 1
            destination.mkdir(parents=True)
            archive = destination / "tables.zip"
            with zipfile.ZipFile(archive, "w") as target:
                target.writestr("document.md", "# Tables")
                target.writestr(
                    "document_content_list.json",
                    json.dumps(
                        [{"type": "table", "page_idx": 0, "table_body": body} for _ in range(100)]
                    ),
                )
            return MinerUArtifactSet(archive)

    bundle = replace(_integrations(), mineru=LargeTables())
    with published_client(postgres_url, tmp_path, bundle, timeout_seconds=180) as (
        client,
        base,
        document,
        _,
    ):
        path = f"/api/v1/knowledge-bases/{base}/documents/{document}"
        opened = []
        read_body = CanonicalReader.read_body

        def record_body(self, record):
            opened.append(str(record.block_id))
            return read_body(self, record)

        with monkeypatch.context() as patch:
            patch.setattr(CanonicalReader, "read_body", record_body)
            first = client.get(path + "/chunks", headers=HEADERS).json()
            assert first["total"] == 100
            assert first["pageSize"] == len(opened) == len(first["items"]) == 20
            opened.clear()
            second = client.get(path + "/chunks", headers=HEADERS, params={"page": 2}).json()
            assert second["pageSize"] == len(opened) == len(second["items"]) == 20
            assert first["items"][0]["chunkId"] != second["items"][0]["chunkId"]
        page = client.get(
            path + "/chunks", headers=HEADERS, params={"pageSize": 150, "pointKinds": "table"}
        )
        assert page.status_code == 200 and len(page.content) < 1024 * 1024
        version = page.json()["versionId"]
        assert page.json()["pageSize"] == 150
        source_path = path + f"/versions/{version}/source-view"
        source = client.get(source_path, headers=HEADERS, params={"pageSize": 50, "page": 2})
        assert source.status_code == 200
        assert source.json()["pageSize"] == 50
        assert source.json()["pages"] == 2 and len(source.json()["items"]) == 50
        assert client.get(source_path, headers=HEADERS, params={"pageSize": 151}).status_code == 422
        items = page.json()["items"]
        assert len(items) == 100 and all(
            item["content"] is None and item["contentAssetId"] for item in items
        )
        asset = client.get(
            path + f"/versions/{version}/assets/{items[0]['contentAssetId']}", headers=HEADERS
        )
        assert asset.status_code == 200 and asset.json()["html"] == body
